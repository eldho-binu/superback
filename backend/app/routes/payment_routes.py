import re
from datetime import datetime, time
from decimal import Decimal
from flask import Blueprint, g, jsonify, request
from pymongo import ASCENDING, DESCENDING
from app.auth import roles_required
from app.db import get_db
from app.services.credit_service import receive_customer_payment
from app.utils.money import money_to_float, round_money, to_decimal
from app.utils.serializers import serialize_customer, serialize_payment, serialize_sale

payment_bp = Blueprint("payments", __name__, url_prefix="/api")


def _parse_date(date_str: str, end_of_day: bool = False):
    if not date_str:
        return None
    d = datetime.strptime(date_str, "%Y-%m-%d").date()
    return datetime.combine(d, time.max if end_of_day else time.min)


@payment_bp.get("/credit/summary")
@roles_required("Owner", "Cashier")
def credit_summary():
    db = get_db()
    search = (request.args.get("search") or "").strip()

    query = {"credit_balance": {"$gt": 0}}
    if search:
        regex = {"$regex": re.escape(search), "$options": "i"}
        query["$or"] = [{"name": regex}, {"phone": regex}, {"customer_code": regex}]

    customers = list(db.customers.find(query, sort=[("credit_balance", DESCENDING), ("name", ASCENDING)]))
    total_credit = Decimal("0.00")
    for c in db.customers.find({"credit_balance": {"$gt": 0}}):
        total_credit = round_money(total_credit + to_decimal(c.get("credit_balance", 0)))

    recent_credit_payments = list(
        db.payments.find(
            {"payment_type": "credit_payment"},
            sort=[("payment_date", DESCENDING), ("id", DESCENDING)],
        ).limit(25)
    )
    recent_credit_sales = list(
        db.sales.find(
            {"balance_due": {"$gt": 0}},
            sort=[("sale_date", DESCENDING), ("id", DESCENDING)],
        ).limit(25)
    )

    return jsonify(
        {
            "total_credit": money_to_float(total_credit),
            "customers_count": len(customers),
            "customers": [serialize_customer(c) for c in customers],
            "recent_payments": [serialize_payment(p) for p in recent_credit_payments],
            "open_credit_sales": [serialize_sale(s) for s in recent_credit_sales],
        }
    )


@payment_bp.post("/credit/pay")
@roles_required("Owner", "Cashier")
def pay_customer_credit():
    data = request.get_json(silent=True) or {}
    data["recorded_by"] = g.current_user["full_name"]
    try:
        customer, payment = receive_customer_payment(data)
        return jsonify(
            {
                "customer": serialize_customer(customer),
                "payment": serialize_payment(payment),
                "message": f"Payment of ₹{payment['amount']:,.2f} recorded for {customer['name']}. Remaining credit: ₹{float(customer['credit_balance']):,.2f}.",
            }
        ), 201
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@payment_bp.get("/payments")
@roles_required("Owner", "Cashier")
def list_payments():
    db = get_db()
    search = (request.args.get("search") or "").strip()
    start_date = _parse_date(request.args.get("start_date", ""), end_of_day=False)
    end_date = _parse_date(request.args.get("end_date", ""), end_of_day=True)
    direction = (request.args.get("direction") or "").strip().lower()
    payment_type = (request.args.get("payment_type") or "").strip().lower()
    payment_method = (request.args.get("payment_method") or "").strip().lower()

    query = {}
    if start_date or end_date:
        date_q = {}
        if start_date:
            date_q["$gte"] = start_date
        if end_date:
            date_q["$lte"] = end_date
        query["payment_date"] = date_q
    if direction:
        query["payment_direction"] = direction
    if payment_type:
        query["payment_type"] = payment_type
    if payment_method:
        query["payment_method"] = payment_method

    payments = [
        serialize_payment(p)
        for p in db.payments.find(query, sort=[("payment_date", DESCENDING), ("id", DESCENDING)])
    ]
    if search:
        s_lower = search.lower()
        payments = [
            item
            for item in payments
            if s_lower in item["transaction_code"].lower()
            or s_lower in item["party_name"].lower()
            or s_lower in item["reference_number"].lower()
            or s_lower in item["invoice_number"].lower()
            or s_lower in item["purchase_number"].lower()
        ]
    return jsonify({"payments": payments})
