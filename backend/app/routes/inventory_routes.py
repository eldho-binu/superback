from decimal import Decimal
from flask import Blueprint, g, jsonify, request
from pymongo import ASCENDING, DESCENDING
from app.auth import login_required, roles_required
from app.db import get_db
from app.services.inventory_service import adjust_stock
from app.utils.money import money_to_float, round_money, round_qty, to_decimal
from app.utils.serializers import serialize_product, serialize_stock_movement

inventory_bp = Blueprint("inventory", __name__, url_prefix="/api")


@inventory_bp.get("/inventory")
@login_required
def get_inventory():
    db = get_db()
    search = (request.args.get("search") or "").strip().lower()
    status_filter = (request.args.get("status") or "").strip().lower()
    category_id = request.args.get("category_id")

    query = {"is_active": True}
    if category_id:
        query["category_id"] = int(category_id)

    cat_map = {c["id"]: c["name"] for c in db.categories.find()}
    sup_map = {s["id"]: s["name"] for s in db.suppliers.find()}

    products = list(db.products.find(query, sort=[("stock_quantity", ASCENDING), ("name", ASCENDING)]))

    in_stock_count = 0
    low_stock_count = 0
    out_of_stock_count = 0
    total_stock_value = Decimal("0.00")

    all_dicts = []
    for p in products:
        serialized = serialize_product(p, cat_map, sup_map)
        status = serialized["stock_status"]
        if status == "Out of Stock":
            out_of_stock_count += 1
        elif status == "Low Stock":
            low_stock_count += 1
        else:
            in_stock_count += 1
        total_stock_value = round_money(
            total_stock_value + to_decimal(p.get("stock_quantity", 0)) * to_decimal(p.get("purchase_price", 0))
        )
        all_dicts.append(serialized)

    filtered = all_dicts
    if search:
        filtered = [
            item
            for item in filtered
            if search in item["name"].lower()
            or search in item["product_code"].lower()
            or search in item["category_name"].lower()
        ]
    if status_filter:
        status_map = {
            "in_stock": "In Stock",
            "in stock": "In Stock",
            "low_stock": "Low Stock",
            "low stock": "Low Stock",
            "out_of_stock": "Out of Stock",
            "out of stock": "Out of Stock",
            "alerts": "ALERT",
        }
        target = status_map.get(status_filter)
        if target == "ALERT":
            filtered = [item for item in filtered if item["stock_status"] in ("Low Stock", "Out of Stock")]
        elif target:
            filtered = [item for item in filtered if item["stock_status"] == target]

    return jsonify(
        {
            "summary": {
                "total_products": len(all_dicts),
                "in_stock_count": in_stock_count,
                "low_stock_count": low_stock_count,
                "out_of_stock_count": out_of_stock_count,
                "total_stock_value": money_to_float(total_stock_value),
            },
            "items": filtered,
        }
    )


@inventory_bp.post("/inventory/adjust")
@roles_required("Owner", "Staff")
def adjust_inventory():
    db = get_db()
    data = request.get_json(silent=True) or {}
    try:
        product_id = data.get("product_id")
        if not product_id:
            raise ValueError("Please select a product.")
        product = db.products.find_one({"id": int(product_id), "is_active": True})
        if not product:
            raise ValueError("Product not found.")

        adj_type = (data.get("adjustment_type") or "add").strip().lower()
        qty = round_qty(data.get("quantity"))
        if qty <= Decimal("0.000"):
            raise ValueError("Adjustment quantity must be greater than zero.")

        reason = (data.get("reason") or "").strip()
        if not reason:
            raise ValueError("Please provide a reason for this stock adjustment.")

        if adj_type == "add":
            delta = qty
            movement_type = "adjustment_add"
        elif adj_type == "remove":
            delta = -qty
            movement_type = "adjustment_remove"
        else:
            raise ValueError("Adjustment type must be 'add' or 'remove'.")

        updated_prod, movement = adjust_stock(
            product_doc=product,
            quantity_change=delta,
            movement_type=movement_type,
            reference_type="manual",
            reference_code=product["product_code"],
            reason=reason,
            created_by=g.current_user["full_name"],
        )
        serialized_prod = serialize_product(updated_prod)
        return jsonify(
            {
                "product": serialized_prod,
                "movement": serialize_stock_movement(movement),
                "message": f"Stock adjusted for '{updated_prod['name']}'. New stock: {serialized_prod['stock_quantity']} {updated_prod['unit']}.",
            }
        ), 201
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@inventory_bp.get("/inventory/movements")
@login_required
def list_movements():
    db = get_db()
    product_id = request.args.get("product_id")
    movement_type = (request.args.get("movement_type") or "").strip().lower()
    limit = min(int(request.args.get("limit", 100)), 500)

    query = {}
    if product_id:
        query["product_id"] = int(product_id)
    if movement_type:
        query["movement_type"] = movement_type

    movements = list(
        db.stock_movements.find(query, sort=[("created_at", DESCENDING), ("id", DESCENDING)]).limit(limit)
    )
    return jsonify({"movements": [serialize_stock_movement(m) for m in movements]})
