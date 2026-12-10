import re
from datetime import datetime, time
from flask import Blueprint, g, jsonify, request
from pymongo import ASCENDING, DESCENDING
from app.auth import roles_required
from app.db import get_db
from app.services.billing_service import create_sale
from app.utils.serializers import serialize_sale

sales_bp = Blueprint("sales", __name__, url_prefix="/api")


def _parse_date(date_str: str, end_of_day: bool = False):
    if not date_str:
        return None
    d = datetime.strptime(date_str, "%Y-%m-%d").date()
    return datetime.combine(d, time.max if end_of_day else time.min)


@sales_bp.get("/sales")
@roles_required("Owner", "Cashier")
def list_sales():
    db = get_db()
    search = (request.args.get("search") or "").strip()
    start_date = _parse_date(request.args.get("start_date", ""), end_of_day=False)
    end_date = _parse_date(request.args.get("end_date", ""), end_of_day=True)
    payment_method = (request.args.get("payment_method") or "").strip().lower()
    payment_status = (request.args.get("payment_status") or "").strip().lower()
    customer_id = request.args.get("customer_id")

    query = {}
    if search:
        regex = {"$regex": re.escape(search), "$options": "i"}
        query["$or"] = [{"invoice_number": regex}, {"customer_name": regex}]
    if start_date or end_date:
        date_q = {}
        if start_date:
            date_q["$gte"] = start_date
        if end_date:
            date_q["$lte"] = end_date
        query["sale_date"] = date_q
    if payment_method:
        query["payment_method"] = payment_method
    if payment_status:
        query["payment_status"] = payment_status
    if customer_id:
        query["customer_id"] = int(customer_id)

    sales = list(db.sales.find(query, sort=[("sale_date", DESCENDING), ("id", DESCENDING)]))
    return jsonify({"sales": [serialize_sale(s) for s in sales]})


@sales_bp.get("/sales/<int:sale_id>")
@roles_required("Owner", "Cashier")
def get_sale(sale_id):
    db = get_db()
    sale = db.sales.find_one({"id": sale_id})
    if not sale:
        return jsonify({"error": "Invoice not found."}), 404

    payments = list(db.payments.find({"sale_id": sale_id}, sort=[("payment_date", ASCENDING)]))
    store = {s["key"]: s["value"] for s in db.settings.find()}
    return jsonify({"sale": serialize_sale(sale, include_items=True, payments=payments), "store": store})


@sales_bp.post("/sales")
@roles_required("Owner", "Cashier")
def create_sale_route():
    db = get_db()
    data = request.get_json(silent=True) or {}
    data["cashier_name"] = g.current_user["full_name"]
    try:
        sale, was_duplicate = create_sale(data)
        payments = list(db.payments.find({"sale_id": sale["id"]}, sort=[("payment_date", ASCENDING)]))
        store = {s["key"]: s["value"] for s in db.settings.find()}
        status_code = 200 if was_duplicate else 201
        message = (
            f"Invoice {sale['invoice_number']} already processed."
            if was_duplicate
            else f"Bill {sale['invoice_number']} created successfully."
        )
        return jsonify(
            {
                "sale": serialize_sale(sale, include_items=True, payments=payments),
                "store": store,
                "duplicate_prevented": was_duplicate,
                "message": message,
            }
        ), status_code
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
