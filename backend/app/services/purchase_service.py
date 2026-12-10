from datetime import datetime
from decimal import Decimal
from app.db import get_db, next_id
from app.services.billing_service import generate_code
from app.services.inventory_service import adjust_stock
from app.utils.dates import now_local
from app.utils.money import round_money, round_qty, to_decimal


def create_purchase(payload: dict) -> dict:
    """Create a supplier purchase order in MongoDB, optionally marking goods received immediately."""
    db = get_db()
    supplier_id = payload.get("supplier_id")
    if not supplier_id:
        raise ValueError("Please select a supplier.")

    supplier = db.suppliers.find_one({"id": int(supplier_id)})
    if not supplier:
        raise ValueError("Selected supplier was not found.")

    items_data = payload.get("items") or []
    if not items_data:
        raise ValueError("Please add at least one product to the purchase.")

    status = (payload.get("status") or "received").strip().lower()
    if status not in ("ordered", "received"):
        raise ValueError("Purchase status must be 'ordered' or 'received'.")

    purchase_date_str = payload.get("purchase_date")
    if purchase_date_str:
        try:
            purchase_dt = datetime.fromisoformat(purchase_date_str)
        except ValueError:
            purchase_dt = datetime.strptime(purchase_date_str, "%Y-%m-%d")
    else:
        purchase_dt = now_local()

    supplier_invoice_no = (payload.get("supplier_invoice_no") or "").strip()[:60]
    notes = (payload.get("notes") or "").strip()[:255]
    created_by = (payload.get("created_by") or "Staff").strip()[:100]
    payment_method = (payload.get("payment_method") or "cash").strip().lower()
    reference_number = (payload.get("reference_number") or "").strip()[:80]

    total_amount = Decimal("0.00")
    prepared_items = []
    for row in items_data:
        if not row.get("product_id"):
            raise ValueError("Each purchase item must specify a product.")
        product = db.products.find_one({"id": int(row["product_id"]), "is_active": True})
        if not product:
            raise ValueError("One of the selected products is unavailable.")

        qty = round_qty(row.get("quantity"))
        if qty <= Decimal("0.000"):
            raise ValueError(f"Quantity for '{product['name']}' must be greater than zero.")

        purchase_price = round_money(row.get("purchase_price", product["purchase_price"]))
        if purchase_price < Decimal("0.00"):
            raise ValueError(f"Purchase price for '{product['name']}' cannot be negative.")

        line_total = round_money(qty * purchase_price)
        total_amount = round_money(total_amount + line_total)
        prepared_items.append((product, qty, purchase_price, line_total))

    amount_paid = round_money(payload.get("amount_paid", 0) or 0)
    if amount_paid < Decimal("0.00"):
        raise ValueError("Amount paid cannot be negative.")
    if amount_paid > total_amount:
        raise ValueError("Amount paid cannot exceed the total purchase amount.")

    balance_due = round_money(total_amount - amount_paid)
    if balance_due == Decimal("0.00") and total_amount >= Decimal("0.00"):
        payment_status = "paid" if amount_paid > Decimal("0.00") or total_amount == Decimal("0.00") else "unpaid"
    elif amount_paid == Decimal("0.00"):
        payment_status = "unpaid"
    else:
        payment_status = "partial"

    po_number = generate_code("PO", "purchases", "purchase_number", when=purchase_dt)
    purchase_id = next_id("purchases", db)
    now = now_local()

    purchase_items_docs = []
    for product, qty, purchase_price, line_total in prepared_items:
        purchase_items_docs.append(
            {
                "product_id": product["id"],
                "product_code": product["product_code"],
                "product_name": product["name"],
                "unit": product["unit"],
                "quantity": float(qty),
                "purchase_price": float(purchase_price),
                "total_price": float(line_total),
            }
        )
        if status == "received":
            db.products.update_one(
                {"id": product["id"]},
                {"$set": {"purchase_price": float(purchase_price), "updated_at": now}},
            )
            adjust_stock(
                product_doc=product,
                quantity_change=qty,
                movement_type="purchase",
                reference_type="purchase",
                reference_id=purchase_id,
                reference_code=po_number,
                reason=f"Stock received from {supplier['name']} ({po_number})",
                created_by=created_by,
            )

    purchase_doc = {
        "id": purchase_id,
        "purchase_number": po_number,
        "supplier_id": supplier["id"],
        "supplier_name": supplier["name"],
        "supplier_invoice_no": supplier_invoice_no,
        "purchase_date": purchase_dt,
        "total_amount": float(total_amount),
        "amount_paid": float(amount_paid),
        "balance_due": float(balance_due),
        "payment_status": payment_status,
        "status": status,
        "notes": notes,
        "items": purchase_items_docs,
        "created_at": now,
    }
    db.purchases.insert_one(purchase_doc)

    if amount_paid > Decimal("0.00"):
        pay_code = generate_code("PAY", "payments", "transaction_code", when=now)
        db.payments.insert_one(
            {
                "id": next_id("payments", db),
                "transaction_code": pay_code,
                "payment_direction": "outgoing",
                "payment_type": "purchase_payment",
                "sale_id": None,
                "invoice_number": "",
                "purchase_id": purchase_id,
                "purchase_number": po_number,
                "customer_id": None,
                "supplier_id": supplier["id"],
                "party_name": supplier["name"],
                "amount": float(amount_paid),
                "tendered_amount": float(amount_paid),
                "change_amount": 0.0,
                "payment_method": payment_method,
                "reference_number": reference_number,
                "payment_date": now,
                "notes": f"Supplier payment for {po_number}",
                "recorded_by": created_by,
            }
        )

    return purchase_doc


def receive_purchase_order(purchase_id: int, created_by: str = "Staff") -> dict:
    """Mark an 'ordered' purchase as received and update inventory."""
    db = get_db()
    purchase = db.purchases.find_one({"id": purchase_id})
    if not purchase:
        raise ValueError("Purchase order not found.")
    if purchase["status"] == "received":
        raise ValueError("This purchase order has already been marked as received.")

    now = now_local()
    for item in purchase.get("items", []):
        product = db.products.find_one({"id": item["product_id"]})
        if not product:
            raise ValueError(f"Product '{item['product_name']}' not found.")
        db.products.update_one(
            {"id": product["id"]},
            {"$set": {"purchase_price": float(round_money(item["purchase_price"])), "updated_at": now}},
        )
        adjust_stock(
            product_doc=product,
            quantity_change=round_qty(item["quantity"]),
            movement_type="purchase",
            reference_type="purchase",
            reference_id=purchase["id"],
            reference_code=purchase["purchase_number"],
            reason=f"Purchase order {purchase['purchase_number']} received",
            created_by=created_by,
        )

    db.purchases.update_one({"id": purchase_id}, {"$set": {"status": "received"}})
    return db.purchases.find_one({"id": purchase_id})


def record_supplier_payment(purchase_id: int, payload: dict) -> tuple[dict, dict]:
    """Record a full or partial payment to a supplier for an existing purchase."""
    db = get_db()
    purchase = db.purchases.find_one({"id": purchase_id})
    if not purchase:
        raise ValueError("Purchase order not found.")

    amount = round_money(payload.get("amount"))
    if amount <= Decimal("0.00"):
        raise ValueError("Payment amount must be greater than zero.")

    current_due = round_money(purchase["balance_due"])
    if current_due <= Decimal("0.00"):
        raise ValueError("This purchase is already fully paid.")
    if amount > current_due:
        raise ValueError(f"Payment amount (₹{amount}) cannot exceed balance due (₹{current_due}).")

    payment_method = (payload.get("payment_method") or "cash").strip().lower()
    reference_number = (payload.get("reference_number") or "").strip()[:80]
    notes = (payload.get("notes") or "").strip()[:255]
    recorded_by = (payload.get("recorded_by") or "Staff").strip()[:100]

    new_paid = round_money(to_decimal(purchase["amount_paid"]) + amount)
    new_due = round_money(current_due - amount)
    new_pay_status = "paid" if new_due == Decimal("0.00") else "partial"

    db.purchases.update_one(
        {"id": purchase_id},
        {
            "$set": {
                "amount_paid": float(new_paid),
                "balance_due": float(new_due),
                "payment_status": new_pay_status,
            }
        },
    )
    updated_purchase = db.purchases.find_one({"id": purchase_id})

    pay_dt = now_local()
    pay_code = generate_code("PAY", "payments", "transaction_code", when=pay_dt)
    payment = {
        "id": next_id("payments", db),
        "transaction_code": pay_code,
        "payment_direction": "outgoing",
        "payment_type": "purchase_payment",
        "sale_id": None,
        "invoice_number": "",
        "purchase_id": purchase["id"],
        "purchase_number": purchase["purchase_number"],
        "customer_id": None,
        "supplier_id": purchase["supplier_id"],
        "party_name": purchase.get("supplier_name", ""),
        "amount": float(amount),
        "tendered_amount": float(amount),
        "change_amount": 0.0,
        "payment_method": payment_method,
        "reference_number": reference_number,
        "payment_date": pay_dt,
        "notes": notes or f"Supplier payment for {purchase['purchase_number']}",
        "recorded_by": recorded_by,
    }
    db.payments.insert_one(payment)
    return updated_purchase, payment
