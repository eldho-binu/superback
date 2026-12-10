from app.db import compute_stock_status
from app.utils.dates import format_dt
from app.utils.money import money_to_float, qty_to_number


def serialize_category(doc: dict) -> dict:
    return {
        "id": doc["id"],
        "name": doc["name"],
        "description": doc.get("description", ""),
        "created_at": format_dt(doc.get("created_at")),
    }


def serialize_supplier(doc: dict) -> dict:
    return {
        "id": doc["id"],
        "name": doc["name"],
        "contact_person": doc.get("contact_person", ""),
        "phone": doc["phone"],
        "email": doc.get("email", ""),
        "address": doc.get("address", ""),
        "gst_number": doc.get("gst_number", ""),
        "created_at": format_dt(doc.get("created_at")),
    }


def serialize_product(doc: dict, cat_map: dict | None = None, sup_map: dict | None = None) -> dict:
    cat_name = doc.get("category_name", "")
    if cat_map is not None and doc.get("category_id") in cat_map:
        cat_name = cat_map[doc["category_id"]]

    sup_name = doc.get("supplier_name", "")
    if sup_map is not None and doc.get("supplier_id") in sup_map:
        sup_name = sup_map[doc["supplier_id"]]

    stock_qty = qty_to_number(doc.get("stock_quantity", 0))
    min_lvl = qty_to_number(doc.get("min_stock_level", 0))
    return {
        "id": doc["id"],
        "product_code": doc["product_code"],
        "name": doc["name"],
        "barcode": doc.get("barcode") or "",
        "category_id": doc["category_id"],
        "category_name": cat_name,
        "supplier_id": doc.get("supplier_id"),
        "supplier_name": sup_name,
        "purchase_price": money_to_float(doc.get("purchase_price", 0)),
        "selling_price": money_to_float(doc.get("selling_price", 0)),
        "stock_quantity": stock_qty,
        "min_stock_level": min_lvl,
        "unit": doc.get("unit", "piece"),
        "stock_status": compute_stock_status(stock_qty, min_lvl),
        "is_active": bool(doc.get("is_active", True)),
        "date_added": format_dt(doc.get("date_added")),
        "updated_at": format_dt(doc.get("updated_at")),
    }


def serialize_customer(doc: dict) -> dict:
    return {
        "id": doc["id"],
        "customer_code": doc["customer_code"],
        "name": doc["name"],
        "phone": doc["phone"],
        "address": doc.get("address", ""),
        "credit_balance": money_to_float(doc.get("credit_balance", 0)),
        "advance_balance": money_to_float(doc.get("advance_balance", 0)),
        "total_purchases": money_to_float(doc.get("total_purchases", 0)),
        "created_at": format_dt(doc.get("created_at")),
    }


def serialize_sale(doc: dict, include_items: bool = False, payments: list | None = None) -> dict:
    data = {
        "id": doc["id"],
        "invoice_number": doc["invoice_number"],
        "customer_id": doc.get("customer_id"),
        "customer_name": doc.get("customer_name", "Walk-in Customer"),
        "customer_phone": doc.get("customer_phone", ""),
        "sale_date": format_dt(doc.get("sale_date")),
        "subtotal": money_to_float(doc.get("subtotal", 0)),
        "discount_amount": money_to_float(doc.get("discount_amount", 0)),
        "tax_percent": money_to_float(doc.get("tax_percent", 0)),
        "tax_amount": money_to_float(doc.get("tax_amount", 0)),
        "total_amount": money_to_float(doc.get("total_amount", 0)),
        "amount_paid": money_to_float(doc.get("amount_paid", 0)),
        "balance_due": money_to_float(doc.get("balance_due", 0)),
        "change_returned": money_to_float(doc.get("change_returned", 0)),
        "payment_method": doc.get("payment_method", "cash"),
        "payment_status": doc.get("payment_status", "paid"),
        "notes": doc.get("notes", ""),
        "cashier_name": doc.get("cashier_name", "Cashier"),
        "created_at": format_dt(doc.get("created_at")),
    }
    if include_items:
        data["items"] = [
            {
                "product_id": item["product_id"],
                "product_code": item.get("product_code", ""),
                "product_name": item["product_name"],
                "unit": item["unit"],
                "quantity": qty_to_number(item["quantity"]),
                "unit_price": money_to_float(item["unit_price"]),
                "total_price": money_to_float(item["total_price"]),
            }
            for item in doc.get("items", [])
        ]
        if payments is not None:
            data["payments"] = [serialize_payment(p) for p in payments]
    return data


def serialize_payment(doc: dict) -> dict:
    tendered = doc.get("tendered_amount")
    return {
        "id": doc["id"],
        "transaction_code": doc["transaction_code"],
        "payment_direction": doc["payment_direction"],
        "payment_type": doc["payment_type"],
        "sale_id": doc.get("sale_id"),
        "invoice_number": doc.get("invoice_number", ""),
        "purchase_id": doc.get("purchase_id"),
        "purchase_number": doc.get("purchase_number", ""),
        "customer_id": doc.get("customer_id"),
        "supplier_id": doc.get("supplier_id"),
        "party_name": doc.get("party_name", ""),
        "amount": money_to_float(doc.get("amount", 0)),
        "tendered_amount": money_to_float(tendered) if tendered is not None else None,
        "change_amount": money_to_float(doc.get("change_amount", 0)),
        "payment_method": doc["payment_method"],
        "reference_number": doc.get("reference_number", ""),
        "payment_date": format_dt(doc.get("payment_date")),
        "notes": doc.get("notes", ""),
        "recorded_by": doc.get("recorded_by", "Cashier"),
    }


def serialize_purchase(doc: dict, include_items: bool = False, payments: list | None = None) -> dict:
    data = {
        "id": doc["id"],
        "purchase_number": doc["purchase_number"],
        "supplier_id": doc["supplier_id"],
        "supplier_name": doc.get("supplier_name", ""),
        "supplier_invoice_no": doc.get("supplier_invoice_no", ""),
        "purchase_date": format_dt(doc.get("purchase_date")),
        "total_amount": money_to_float(doc.get("total_amount", 0)),
        "amount_paid": money_to_float(doc.get("amount_paid", 0)),
        "balance_due": money_to_float(doc.get("balance_due", 0)),
        "payment_status": doc.get("payment_status", "unpaid"),
        "status": doc.get("status", "received"),
        "notes": doc.get("notes", ""),
        "created_at": format_dt(doc.get("created_at")),
    }
    if include_items:
        data["items"] = [
            {
                "product_id": item["product_id"],
                "product_code": item.get("product_code", ""),
                "product_name": item["product_name"],
                "unit": item["unit"],
                "quantity": qty_to_number(item["quantity"]),
                "purchase_price": money_to_float(item["purchase_price"]),
                "total_price": money_to_float(item["total_price"]),
            }
            for item in doc.get("items", [])
        ]
        if payments is not None:
            data["payments"] = [serialize_payment(p) for p in payments]
    return data


def serialize_stock_movement(doc: dict) -> dict:
    return {
        "id": doc["id"],
        "product_id": doc["product_id"],
        "product_code": doc.get("product_code", ""),
        "product_name": doc.get("product_name", ""),
        "unit": doc.get("unit", ""),
        "movement_type": doc["movement_type"],
        "quantity_change": qty_to_number(doc.get("quantity_change", 0)),
        "previous_stock": qty_to_number(doc.get("previous_stock", 0)),
        "new_stock": qty_to_number(doc.get("new_stock", 0)),
        "reference_type": doc.get("reference_type", ""),
        "reference_id": doc.get("reference_id"),
        "reference_code": doc.get("reference_code", ""),
        "reason": doc.get("reason", ""),
        "created_by": doc.get("created_by", "Staff"),
        "created_at": format_dt(doc.get("created_at")),
    }
