import re
from datetime import datetime, time
from flask import Blueprint, g, jsonify, request
from pymongo import ASCENDING, DESCENDING
from app.auth import login_required, roles_required
from app.db import get_db, next_id
from app.services.purchase_service import (
    create_purchase,
    receive_purchase_order,
    record_supplier_payment,
)
from app.utils.dates import now_local
from app.utils.serializers import serialize_payment, serialize_purchase, serialize_supplier

purchase_bp = Blueprint("purchases", __name__, url_prefix="/api")


def _parse_date(date_str: str, end_of_day: bool = False):
    if not date_str:
        return None
    d = datetime.strptime(date_str, "%Y-%m-%d").date()
    return datetime.combine(d, time.max if end_of_day else time.min)


@purchase_bp.get("/suppliers")
@login_required
def list_suppliers():
    db = get_db()
    search = (request.args.get("search") or "").strip()
    query = {}
    if search:
        regex = {"$regex": re.escape(search), "$options": "i"}
        query["$or"] = [{"name": regex}, {"contact_person": regex}, {"phone": regex}]
    suppliers = list(db.suppliers.find(query, sort=[("name", ASCENDING)]))
    return jsonify({"suppliers": [serialize_supplier(s) for s in suppliers]})


@purchase_bp.post("/suppliers")
@roles_required("Owner", "Staff")
def create_supplier():
    db = get_db()
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    phone = (data.get("phone") or "").strip()
    if not name:
        return jsonify({"error": "Supplier name is required."}), 400
    if not phone:
        return jsonify({"error": "Supplier phone number is required."}), 400

    supplier = {
        "id": next_id("suppliers", db),
        "name": name,
        "contact_person": (data.get("contact_person") or "").strip(),
        "phone": phone,
        "email": (data.get("email") or "").strip(),
        "address": (data.get("address") or "").strip(),
        "gst_number": (data.get("gst_number") or "").strip(),
        "created_at": now_local(),
    }
    db.suppliers.insert_one(supplier)
    return jsonify({"supplier": serialize_supplier(supplier), "message": f"Supplier '{supplier['name']}' added successfully."}), 201


@purchase_bp.put("/suppliers/<int:supplier_id>")
@roles_required("Owner", "Staff")
def update_supplier(supplier_id):
    db = get_db()
    supplier = db.suppliers.find_one({"id": supplier_id})
    if not supplier:
        return jsonify({"error": "Supplier not found."}), 404

    data = request.get_json(silent=True) or {}
    name = ((data.get("name") if "name" in data else supplier["name"]) or "").strip()
    phone = ((data.get("phone") if "phone" in data else supplier["phone"]) or "").strip()
    if not name:
        return jsonify({"error": "Supplier name is required."}), 400
    if not phone:
        return jsonify({"error": "Supplier phone number is required."}), 400

    updates = {"name": name, "phone": phone}
    for field in ("contact_person", "email", "address", "gst_number"):
        if field in data:
            updates[field] = (data.get(field) or "").strip()

    db.suppliers.update_one({"id": supplier_id}, {"$set": updates})
    if "name" in updates:
        db.products.update_many({"supplier_id": supplier_id}, {"$set": {"supplier_name": updates["name"]}})
    updated = db.suppliers.find_one({"id": supplier_id})
    return jsonify({"supplier": serialize_supplier(updated), "message": f"Supplier '{updated['name']}' updated."})


@purchase_bp.get("/purchases")
@roles_required("Owner", "Staff", "Cashier")
def list_purchases():
    db = get_db()
    search = (request.args.get("search") or "").strip()
    supplier_id = request.args.get("supplier_id")
    status = (request.args.get("status") or "").strip().lower()
    payment_status = (request.args.get("payment_status") or "").strip().lower()
    start_date = _parse_date(request.args.get("start_date", ""), end_of_day=False)
    end_date = _parse_date(request.args.get("end_date", ""), end_of_day=True)

    query = {}
    if supplier_id:
        query["supplier_id"] = int(supplier_id)
    if status:
        query["status"] = status
    if payment_status:
        query["payment_status"] = payment_status
    if start_date or end_date:
        date_q = {}
        if start_date:
            date_q["$gte"] = start_date
        if end_date:
            date_q["$lte"] = end_date
        query["purchase_date"] = date_q

    results = [
        serialize_purchase(p)
        for p in db.purchases.find(query, sort=[("purchase_date", DESCENDING), ("id", DESCENDING)])
    ]
    if search:
        s_lower = search.lower()
        results = [
            p
            for p in results
            if s_lower in p["purchase_number"].lower()
            or s_lower in p["supplier_name"].lower()
            or s_lower in p["supplier_invoice_no"].lower()
        ]
    return jsonify({"purchases": results})


@purchase_bp.get("/purchases/<int:purchase_id>")
@roles_required("Owner", "Staff")
def get_purchase(purchase_id):
    db = get_db()
    purchase = db.purchases.find_one({"id": purchase_id})
    if not purchase:
        return jsonify({"error": "Purchase record not found."}), 404
    payments = list(db.payments.find({"purchase_id": purchase_id}, sort=[("payment_date", ASCENDING)]))
    return jsonify({"purchase": serialize_purchase(purchase, include_items=True, payments=payments)})


@purchase_bp.post("/purchases")
@roles_required("Owner", "Staff")
def create_purchase_route():
    data = request.get_json(silent=True) or {}
    data["created_by"] = g.current_user["full_name"]
    try:
        purchase = create_purchase(data)
        msg = (
            f"Purchase {purchase['purchase_number']} saved and stock updated."
            if purchase["status"] == "received"
            else f"Purchase order {purchase['purchase_number']} created."
        )
        return jsonify({"purchase": serialize_purchase(purchase, include_items=True), "message": msg}), 201
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@purchase_bp.post("/purchases/<int:purchase_id>/receive")
@roles_required("Owner", "Staff")
def receive_purchase_route(purchase_id):
    try:
        purchase = receive_purchase_order(purchase_id, created_by=g.current_user["full_name"])
        return jsonify(
            {
                "purchase": serialize_purchase(purchase, include_items=True),
                "message": f"Goods received for {purchase['purchase_number']}. Inventory updated.",
            }
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@purchase_bp.post("/purchases/<int:purchase_id>/pay")
@roles_required("Owner", "Staff")
def pay_supplier_route(purchase_id):
    data = request.get_json(silent=True) or {}
    data["recorded_by"] = g.current_user["full_name"]
    try:
        purchase, payment = record_supplier_payment(purchase_id, data)
        return jsonify(
            {
                "purchase": serialize_purchase(purchase, include_items=True),
                "payment": serialize_payment(payment),
                "message": f"Supplier payment of ₹{payment['amount']:,.2f} recorded for {purchase['purchase_number']}.",
            }
        ), 201
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
