from decimal import Decimal
from pymongo import ReturnDocument
from app.db import get_db, next_id
from app.utils.dates import now_local
from app.utils.money import qty_to_number, round_qty


def adjust_stock(
    product_doc: dict,
    quantity_change,
    movement_type: str,
    reference_type: str = "",
    reference_id: int | None = None,
    reference_code: str = "",
    reason: str = "",
    created_by: str = "Staff",
) -> tuple[dict, dict]:
    """
    Atomically apply a validated stock change in MongoDB and insert a StockMovement record.
    Returns (updated_product_doc, movement_doc).
    """
    db = get_db()
    qty_delta = round_qty(quantity_change)
    if qty_delta == Decimal("0.000"):
        raise ValueError("Stock quantity change cannot be zero.")

    delta_float = float(qty_delta)
    now = now_local()

    if qty_delta < Decimal("0.000"):
        required = float(abs(qty_delta))
        updated = db.products.find_one_and_update(
            {
                "id": product_doc["id"],
                "is_active": True,
                "stock_quantity": {"$gte": required - 1e-9},
            },
            {
                "$inc": {"stock_quantity": delta_float},
                "$set": {"updated_at": now},
            },
            return_document=ReturnDocument.AFTER,
        )
        if not updated:
            current = db.products.find_one({"id": product_doc["id"]})
            avail = qty_to_number(current.get("stock_quantity", 0)) if current else 0
            raise ValueError(
                f"Insufficient stock for '{product_doc['name']}'. Available: {avail} {product_doc['unit']}, requested deduction: {abs(qty_delta)} {product_doc['unit']}."
            )
    else:
        updated = db.products.find_one_and_update(
            {"id": product_doc["id"], "is_active": True},
            {
                "$inc": {"stock_quantity": delta_float},
                "$set": {"updated_at": now},
            },
            return_document=ReturnDocument.AFTER,
        )
        if not updated:
            raise ValueError(f"Product '{product_doc['name']}' not found.")

    # Normalize rounded stock_quantity to 3 decimals to avoid float precision drift
    clean_new_stock = round_qty(updated["stock_quantity"])
    if clean_new_stock < Decimal("0.000"):
        clean_new_stock = Decimal("0.000")
    previous_stock = round_qty(clean_new_stock - qty_delta)

    db.products.update_one(
        {"id": updated["id"]},
        {"$set": {"stock_quantity": float(clean_new_stock)}},
    )
    updated["stock_quantity"] = float(clean_new_stock)

    movement = {
        "id": next_id("stock_movements", db),
        "product_id": updated["id"],
        "product_code": updated["product_code"],
        "product_name": updated["name"],
        "unit": updated["unit"],
        "movement_type": movement_type,
        "quantity_change": float(qty_delta),
        "previous_stock": float(previous_stock),
        "new_stock": float(clean_new_stock),
        "reference_type": reference_type,
        "reference_id": reference_id,
        "reference_code": reference_code,
        "reason": reason,
        "created_by": created_by,
        "created_at": now,
    }
    db.stock_movements.insert_one(movement)
    return updated, movement
