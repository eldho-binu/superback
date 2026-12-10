import re
from decimal import Decimal
from flask import Blueprint, g, jsonify, request
from pymongo import ASCENDING, DESCENDING
from app.auth import login_required, roles_required
from app.db import get_db, next_id
from app.services.inventory_service import adjust_stock
from app.utils.dates import now_local
from app.utils.money import round_money, round_qty
from app.utils.serializers import serialize_category, serialize_product

product_bp = Blueprint("products", __name__, url_prefix="/api")


def _next_product_code(db) -> str:
    last = db.products.find_one(sort=[("id", DESCENDING)])
    next_num = (last["id"] + 1) if last else 1
    while True:
        code = f"PRD-{next_num:03d}"
        if not db.products.find_one({"product_code": code}):
            return code
        next_num += 1


@product_bp.get("/categories")
@login_required
def list_categories():
    db = get_db()
    categories = list(db.categories.find(sort=[("name", ASCENDING)]))
    return jsonify({"categories": [serialize_category(c) for c in categories]})


@product_bp.post("/categories")
@roles_required("Owner", "Staff")
def create_category():
    db = get_db()
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Category name is required."}), 400
    if db.categories.find_one({"name": {"$regex": f"^{re.escape(name)}$", "$options": "i"}}):
        return jsonify({"error": f"Category '{name}' already exists."}), 400

    cat = {
        "id": next_id("categories", db),
        "name": name,
        "description": (data.get("description") or "").strip(),
        "created_at": now_local(),
    }
    db.categories.insert_one(cat)
    return jsonify({"category": serialize_category(cat), "message": "Category added successfully."}), 201


@product_bp.get("/products")
@login_required
def list_products():
    db = get_db()
    search = (request.args.get("search") or "").strip()
    category_id = request.args.get("category_id")
    stock_status = (request.args.get("stock_status") or "").strip().lower()
    include_inactive = request.args.get("include_inactive", "false").lower() == "true"

    query = {}
    if not include_inactive:
        query["is_active"] = True

    if search:
        regex = {"$regex": re.escape(search), "$options": "i"}
        query["$or"] = [{"name": regex}, {"product_code": regex}, {"barcode": regex}]

    if category_id:
        query["category_id"] = int(category_id)

    cat_map = {c["id"]: c["name"] for c in db.categories.find()}
    sup_map = {s["id"]: s["name"] for s in db.suppliers.find()}

    products = [
        serialize_product(p, cat_map, sup_map)
        for p in db.products.find(query, sort=[("name", ASCENDING)])
    ]

    if stock_status:
        status_map = {
            "in_stock": "In Stock",
            "in stock": "In Stock",
            "low_stock": "Low Stock",
            "low stock": "Low Stock",
            "out_of_stock": "Out of Stock",
            "out of stock": "Out of Stock",
        }
        target_status = status_map.get(stock_status)
        if target_status:
            products = [p for p in products if p["stock_status"] == target_status]

    return jsonify({"products": products})


@product_bp.get("/products/<int:product_id>")
@login_required
def get_product(product_id):
    db = get_db()
    product = db.products.find_one({"id": product_id})
    if not product:
        return jsonify({"error": "Product not found."}), 404
    cat_map = {c["id"]: c["name"] for c in db.categories.find()}
    sup_map = {s["id"]: s["name"] for s in db.suppliers.find()}
    return jsonify({"product": serialize_product(product, cat_map, sup_map)})


@product_bp.post("/products")
@roles_required("Owner", "Staff")
def create_product():
    db = get_db()
    data = request.get_json(silent=True) or {}
    try:
        name = (data.get("name") or "").strip()
        if not name:
            raise ValueError("Product name is required.")

        category_id = data.get("category_id")
        category = db.categories.find_one({"id": int(category_id)}) if category_id else None
        if not category:
            raise ValueError("Please select a valid category.")

        supplier_id = data.get("supplier_id")
        supplier = None
        if supplier_id not in (None, "", 0, "0"):
            supplier = db.suppliers.find_one({"id": int(supplier_id)})
            if not supplier:
                raise ValueError("Selected supplier was not found.")
            supplier_id = int(supplier_id)
        else:
            supplier_id = None

        purchase_price = round_money(data.get("purchase_price"))
        selling_price = round_money(data.get("selling_price"))
        if purchase_price < Decimal("0.00") or selling_price < Decimal("0.00"):
            raise ValueError("Purchase price and selling price cannot be negative.")
        if selling_price == Decimal("0.00"):
            raise ValueError("Selling price must be greater than zero.")

        stock_qty = round_qty(data.get("stock_quantity", 0) or 0)
        min_stock = round_qty(data.get("min_stock_level", 5) or 0)
        if stock_qty < Decimal("0.000") or min_stock < Decimal("0.000"):
            raise ValueError("Stock quantities cannot be negative.")

        unit = (data.get("unit") or "piece").strip()[:30] or "piece"
        barcode = (data.get("barcode") or "").strip()[:64] or None
        if barcode and db.products.find_one({"barcode": barcode}):
            raise ValueError(f"Barcode '{barcode}' is already assigned to another product.")

        product_code = (data.get("product_code") or "").strip().upper() or _next_product_code(db)
        if db.products.find_one({"product_code": product_code}):
            raise ValueError(f"Product ID '{product_code}' already exists.")

        now = now_local()
        product = {
            "id": next_id("products", db),
            "product_code": product_code,
            "name": name,
            "category_id": int(category_id),
            "category_name": category["name"],
            "supplier_id": supplier_id,
            "supplier_name": supplier["name"] if supplier else "",
            "purchase_price": float(purchase_price),
            "selling_price": float(selling_price),
            "stock_quantity": 0.0,
            "min_stock_level": float(min_stock),
            "unit": unit,
            "is_active": True,
            "date_added": now,
            "updated_at": now,
        }
        if barcode:
            product["barcode"] = barcode

        db.products.insert_one(product)

        if stock_qty > Decimal("0.000"):
            product, _ = adjust_stock(
                product_doc=product,
                quantity_change=stock_qty,
                movement_type="opening_stock",
                reference_type="manual",
                reference_code=product_code,
                reason="Opening stock added with product",
                created_by=g.current_user["full_name"],
            )

        return jsonify({"product": serialize_product(product), "message": f"Product '{product['name']}' added successfully."}), 201

    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@product_bp.put("/products/<int:product_id>")
@roles_required("Owner", "Staff")
def update_product(product_id):
    db = get_db()
    product = db.products.find_one({"id": product_id})
    if not product:
        return jsonify({"error": "Product not found."}), 404

    data = request.get_json(silent=True) or {}
    try:
        updates = {}
        unset_fields = {}

        name = (data.get("name") if "name" in data else product["name"]) or ""
        name = name.strip()
        if not name:
            raise ValueError("Product name is required.")
        updates["name"] = name

        if "category_id" in data:
            cat = db.categories.find_one({"id": int(data["category_id"])}) if data["category_id"] else None
            if not cat:
                raise ValueError("Please select a valid category.")
            updates["category_id"] = cat["id"]
            updates["category_name"] = cat["name"]

        if "supplier_id" in data:
            sid = data["supplier_id"]
            if sid not in (None, "", 0, "0"):
                sup = db.suppliers.find_one({"id": int(sid)})
                if not sup:
                    raise ValueError("Selected supplier was not found.")
                updates["supplier_id"] = sup["id"]
                updates["supplier_name"] = sup["name"]
            else:
                updates["supplier_id"] = None
                updates["supplier_name"] = ""

        if "purchase_price" in data:
            pp = round_money(data["purchase_price"])
            if pp < Decimal("0.00"):
                raise ValueError("Purchase price cannot be negative.")
            updates["purchase_price"] = float(pp)

        if "selling_price" in data:
            sp = round_money(data["selling_price"])
            if sp <= Decimal("0.00"):
                raise ValueError("Selling price must be greater than zero.")
            updates["selling_price"] = float(sp)

        if "min_stock_level" in data:
            ms = round_qty(data["min_stock_level"])
            if ms < Decimal("0.000"):
                raise ValueError("Minimum stock level cannot be negative.")
            updates["min_stock_level"] = float(ms)

        if "unit" in data and (data["unit"] or "").strip():
            updates["unit"] = data["unit"].strip()[:30]

        if "barcode" in data:
            barcode = (data["barcode"] or "").strip()[:64] or None
            if barcode:
                dup = db.products.find_one({"barcode": barcode, "id": {"$ne": product_id}})
                if dup:
                    raise ValueError(f"Barcode '{barcode}' is already assigned to '{dup['name']}'.")
                updates["barcode"] = barcode
            else:
                unset_fields["barcode"] = ""

        updates["updated_at"] = now_local()
        update_ops = {"$set": updates}
        if unset_fields:
            update_ops["$unset"] = unset_fields

        db.products.update_one({"id": product_id}, update_ops)
        product = db.products.find_one({"id": product_id})

        if "stock_quantity" in data and data["stock_quantity"] is not None:
            desired_stock = round_qty(data["stock_quantity"])
            if desired_stock < Decimal("0.000"):
                raise ValueError("Available stock cannot be negative.")
            current_stock = round_qty(product.get("stock_quantity", 0))
            diff = round_qty(desired_stock - current_stock)
            if diff != Decimal("0.000"):
                product, _ = adjust_stock(
                    product_doc=product,
                    quantity_change=diff,
                    movement_type="adjustment_add" if diff > 0 else "adjustment_remove",
                    reference_type="manual",
                    reference_code=product["product_code"],
                    reason="Stock updated from Product Edit",
                    created_by=g.current_user["full_name"],
                )

        return jsonify({"product": serialize_product(product), "message": f"Product '{product['name']}' updated successfully."})

    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@product_bp.delete("/products/<int:product_id>")
@roles_required("Owner")
def delete_product(product_id):
    db = get_db()
    product = db.products.find_one({"id": product_id})
    if not product:
        return jsonify({"error": "Product not found."}), 404

    has_history = (
        db.sales.find_one({"items.product_id": product_id}) is not None
        or db.purchases.find_one({"items.product_id": product_id}) is not None
    )

    name = product["name"]
    if has_history:
        db.products.update_one(
            {"id": product_id},
            {"$set": {"is_active": False, "updated_at": now_local()}},
        )
        return jsonify(
            {
                "message": f"Product '{name}' has past transactions, so it was archived from active sale while keeping all history intact."
            }
        )

    db.stock_movements.delete_many({"product_id": product_id})
    db.products.delete_one({"id": product_id})
    return jsonify({"message": f"Product '{name}' deleted successfully."})
