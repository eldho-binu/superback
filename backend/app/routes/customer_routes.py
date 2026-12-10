import re
from flask import Blueprint, jsonify, request
from pymongo import ASCENDING, DESCENDING
from app.auth import login_required, roles_required
from app.db import get_db, next_id
from app.utils.dates import now_local
from app.utils.serializers import serialize_customer, serialize_payment, serialize_sale

customer_bp = Blueprint("customers", __name__, url_prefix="/api")


def _next_customer_code(db) -> str:
    last = db.customers.find_one(sort=[("id", DESCENDING)])
    next_num = (last["id"] + 1) if last else 1
    while True:
        code = f"CUST-{next_num:03d}"
        if not db.customers.find_one({"customer_code": code}):
            return code
        next_num += 1


@customer_bp.get("/customers")
@login_required
def list_customers():
    db = get_db()
    search = (request.args.get("search") or "").strip()
    has_credit = request.args.get("has_credit", "false").lower() == "true"

    query = {}
    if search:
        regex = {"$regex": re.escape(search), "$options": "i"}
        query["$or"] = [{"name": regex}, {"phone": regex}, {"customer_code": regex}]
    if has_credit:
        query["credit_balance"] = {"$gt": 0}

    customers = list(db.customers.find(query, sort=[("name", ASCENDING)]))
    return jsonify({"customers": [serialize_customer(c) for c in customers]})


@customer_bp.get("/customers/<int:customer_id>")
@roles_required("Owner", "Cashier")
def get_customer(customer_id):
    db = get_db()
    customer = db.customers.find_one({"id": customer_id})
    if not customer:
        return jsonify({"error": "Customer not found."}), 404

    sales = list(db.sales.find({"customer_id": customer_id}, sort=[("sale_date", DESCENDING), ("id", DESCENDING)]))
    payments = list(db.payments.find({"customer_id": customer_id}, sort=[("payment_date", DESCENDING), ("id", DESCENDING)]))
    return jsonify(
        {
            "customer": serialize_customer(customer),
            "sales": [serialize_sale(s) for s in sales],
            "payments": [serialize_payment(p) for p in payments],
        }
    )


@customer_bp.post("/customers")
@roles_required("Owner", "Cashier")
def create_customer():
    db = get_db()
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    phone = (data.get("phone") or "").strip()
    address = (data.get("address") or "").strip()

    if not name:
        return jsonify({"error": "Customer name is required."}), 400
    if not phone:
        return jsonify({"error": "Phone number is required."}), 400

    customer = {
        "id": next_id("customers", db),
        "customer_code": _next_customer_code(db),
        "name": name,
        "phone": phone,
        "address": address,
        "credit_balance": 0.0,
        "advance_balance": 0.0,
        "total_purchases": 0.0,
        "created_at": now_local(),
    }
    db.customers.insert_one(customer)
    return jsonify({"customer": serialize_customer(customer), "message": f"Customer '{customer['name']}' added successfully."}), 201


@customer_bp.put("/customers/<int:customer_id>")
@roles_required("Owner", "Cashier")
def update_customer(customer_id):
    db = get_db()
    customer = db.customers.find_one({"id": customer_id})
    if not customer:
        return jsonify({"error": "Customer not found."}), 404

    data = request.get_json(silent=True) or {}
    name = ((data.get("name") if "name" in data else customer["name"]) or "").strip()
    phone = ((data.get("phone") if "phone" in data else customer["phone"]) or "").strip()

    if not name:
        return jsonify({"error": "Customer name is required."}), 400
    if not phone:
        return jsonify({"error": "Phone number is required."}), 400

    updates = {"name": name, "phone": phone}
    if "address" in data:
        updates["address"] = (data.get("address") or "").strip()

    db.customers.update_one({"id": customer_id}, {"$set": updates})
    updated = db.customers.find_one({"id": customer_id})
    return jsonify({"customer": serialize_customer(updated), "message": f"Customer '{updated['name']}' updated successfully."})
