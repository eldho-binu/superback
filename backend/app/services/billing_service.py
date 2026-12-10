from decimal import Decimal
from pymongo import DESCENDING
from app.db import get_db, next_id
from app.services.inventory_service import adjust_stock
from app.utils.dates import now_local
from app.utils.money import round_money, round_qty, to_decimal


def generate_code(prefix: str, collection_name: str, field_name: str, when=None) -> str:
    """Generate a readable sequential code like INV-20261208-0001."""
    db = get_db()
    dt = when or now_local()
    date_part = dt.strftime("%Y%m%d")
    full_prefix = f"{prefix}-{date_part}-"

    last_doc = db[collection_name].find_one(
        {field_name: {"$regex": f"^{full_prefix}"}},
        sort=[(field_name, DESCENDING)],
    )
    seq = 1
    if last_doc and last_doc.get(field_name):
        try:
            seq = int(last_doc[field_name].split("-")[-1]) + 1
        except (ValueError, IndexError):
            seq = 1
    return f"{full_prefix}{seq:04d}"


def _get_setting_bool(key: str, default: bool = False) -> bool:
    db = get_db()
    setting = db.settings.find_one({"key": key})
    if not setting:
        return default
    return str(setting.get("value", "")).strip().lower() in ("true", "1", "yes", "on")


def _get_setting_decimal(key: str, default: str = "0") -> Decimal:
    db = get_db()
    setting = db.settings.find_one({"key": key})
    if not setting or setting.get("value", "") == "":
        return to_decimal(default)
    return to_decimal(setting["value"])


def create_sale(payload: dict) -> tuple[dict, bool]:
    """
    Process a complete billing transaction with compensating rollback if any step fails.
    Returns (sale_doc, was_duplicate).
    """
    db = get_db()
    client_request_id = (payload.get("client_request_id") or "").strip() or None
    if client_request_id:
        existing = db.sales.find_one({"client_request_id": client_request_id})
        if existing:
            return existing, True

    items_data = payload.get("items") or []
    if not items_data:
        raise ValueError("Please add at least one product to the bill.")

    customer_id = payload.get("customer_id")
    customer = None
    if customer_id not in (None, "", 0, "0"):
        customer = db.customers.find_one({"id": int(customer_id)})
        if not customer:
            raise ValueError("Selected customer was not found.")

    payment_method = (payload.get("payment_method") or "cash").strip().lower()
    if payment_method not in ("cash", "debit_card", "credit", "split"):
        raise ValueError("Invalid payment method. Choose cash, debit_card, credit, or split.")

    if payment_method == "credit" and not customer:
        raise ValueError("Credit sales require selecting a registered customer.")

    cashier_name = (payload.get("cashier_name") or "Cashier").strip()[:100]
    notes = (payload.get("notes") or "").strip()[:255]
    reference_number = (payload.get("reference_number") or "").strip()[:80]

    merged_items = []
    seen_products = {}
    for row in items_data:
        if not row.get("product_id"):
            raise ValueError("Each billing row must specify a valid product.")
        pid = int(row["product_id"])
        qty = round_qty(row.get("quantity"))
        if qty <= Decimal("0.000"):
            raise ValueError("Product quantity must be greater than zero.")
        if pid in seen_products:
            merged_items[seen_products[pid]]["quantity"] += qty
        else:
            seen_products[pid] = len(merged_items)
            merged_items.append({"product_id": pid, "quantity": qty})

    sale_dt = now_local()

    # Validate products and compute totals BEFORE mutating any stock
    subtotal = Decimal("0.00")
    prepared_items = []
    for entry in merged_items:
        product = db.products.find_one({"id": entry["product_id"], "is_active": True})
        if not product:
            raise ValueError("One of the selected products is unavailable or deleted.")

        qty = round_qty(entry["quantity"])
        avail = round_qty(product.get("stock_quantity", 0))
        if avail < qty:
            raise ValueError(
                f"Insufficient stock for '{product['name']}'. Available: {avail} {product['unit']}."
            )

        unit_price = round_money(product["selling_price"])
        line_total = round_money(qty * unit_price)
        subtotal = round_money(subtotal + line_total)
        prepared_items.append((product, qty, unit_price, line_total))

    discount_amount = round_money(payload.get("discount_amount", 0) or 0)
    if discount_amount < Decimal("0.00"):
        raise ValueError("Discount cannot be negative.")
    if discount_amount > subtotal:
        raise ValueError("Discount cannot exceed the bill subtotal.")

    taxable_amount = round_money(subtotal - discount_amount)
    tax_enabled = _get_setting_bool("tax_enabled", False)
    if "tax_percent" in payload and payload.get("tax_percent") is not None:
        tax_percent = round_money(payload.get("tax_percent"))
    elif tax_enabled:
        tax_percent = round_money(_get_setting_decimal("default_tax_percent", "0"))
    else:
        tax_percent = Decimal("0.00")

    if tax_percent < Decimal("0.00") or tax_percent > Decimal("100.00"):
        raise ValueError("Tax percentage must be between 0 and 100.")

    tax_amount = round_money(taxable_amount * tax_percent / Decimal("100.00"))
    total_amount = round_money(taxable_amount + tax_amount)

    cash_tendered = Decimal("0.00")
    cash_applied = Decimal("0.00")
    card_applied = Decimal("0.00")
    change_returned = Decimal("0.00")

    if payment_method == "cash":
        cash_tendered = round_money(
            payload.get("cash_received", payload.get("amount_paid", total_amount))
        )
        if cash_tendered < total_amount:
            raise ValueError(
                f"Cash received (₹{cash_tendered}) is less than the payable amount (₹{total_amount})."
            )
        cash_applied = total_amount
        change_returned = round_money(cash_tendered - total_amount)

    elif payment_method == "debit_card":
        card_amount = round_money(
            payload.get("card_amount", payload.get("amount_paid", total_amount))
        )
        if card_amount != total_amount:
            raise ValueError(
                f"Debit card payment (₹{card_amount}) must equal the payable amount (₹{total_amount})."
            )
        card_applied = total_amount

    elif payment_method == "credit":
        upfront_cash = round_money(payload.get("cash_received", 0) or 0)
        upfront_card = round_money(payload.get("card_amount", 0) or 0)
        if upfront_cash < Decimal("0.00") or upfront_card < Decimal("0.00"):
            raise ValueError("Upfront payment amounts cannot be negative.")
        if upfront_cash == Decimal("0.00") and upfront_card == Decimal("0.00") and payload.get("amount_paid"):
            upfront_cash = round_money(payload.get("amount_paid"))

        if upfront_card > total_amount:
            raise ValueError("Debit card amount cannot exceed the total bill amount.")

        remaining_after_card = round_money(total_amount - upfront_card)
        if upfront_cash > remaining_after_card:
            cash_tendered = upfront_cash
            cash_applied = remaining_after_card
            change_returned = round_money(upfront_cash - remaining_after_card)
        else:
            cash_tendered = upfront_cash
            cash_applied = upfront_cash
        card_applied = upfront_card

    elif payment_method == "split":
        cash_tendered = round_money(payload.get("cash_received", 0) or 0)
        card_applied = round_money(payload.get("card_amount", 0) or 0)
        if cash_tendered < Decimal("0.00") or card_applied < Decimal("0.00"):
            raise ValueError("Split payment amounts cannot be negative.")
        if cash_tendered == Decimal("0.00") and card_applied == Decimal("0.00"):
            raise ValueError("Enter cash and/or debit card amounts for split payment.")
        if card_applied > total_amount:
            raise ValueError("Debit card portion cannot exceed the total bill amount.")

        remaining_after_card = round_money(total_amount - card_applied)
        if cash_tendered >= remaining_after_card:
            cash_applied = remaining_after_card
            change_returned = round_money(cash_tendered - remaining_after_card)
        else:
            if not customer:
                raise ValueError(
                    "Total split payment is less than the bill amount. Select a registered customer to put the remaining balance on credit."
                )
            cash_applied = cash_tendered

    amount_paid = round_money(cash_applied + card_applied)
    balance_due = round_money(total_amount - amount_paid)
    if balance_due < Decimal("0.00"):
        balance_due = Decimal("0.00")

    if balance_due == Decimal("0.00"):
        payment_status = "paid"
    elif amount_paid == Decimal("0.00"):
        payment_status = "unpaid"
    else:
        payment_status = "partial"

    invoice_number = generate_code("INV", "sales", "invoice_number", when=sale_dt)
    sale_id = next_id("sales", db)

    sale_items_docs = []
    deducted_rollback = []
    created_movement_ids = []

    try:
        for product, qty, unit_price, line_total in prepared_items:
            _, mv = adjust_stock(
                product_doc=product,
                quantity_change=-qty,
                movement_type="sale",
                reference_type="sale",
                reference_id=sale_id,
                reference_code=invoice_number,
                reason=f"Sold via {invoice_number}",
                created_by=cashier_name,
            )
            deducted_rollback.append((product["id"], qty))
            created_movement_ids.append(mv["id"])
            sale_items_docs.append(
                {
                    "product_id": product["id"],
                    "product_code": product["product_code"],
                    "product_name": product["name"],
                    "unit": product["unit"],
                    "quantity": float(qty),
                    "unit_price": float(unit_price),
                    "total_price": float(line_total),
                }
            )

        sale_doc = {
            "id": sale_id,
            "invoice_number": invoice_number,
            "customer_id": customer["id"] if customer else None,
            "customer_name": customer["name"] if customer else "Walk-in Customer",
            "customer_phone": customer["phone"] if customer else "",
            "sale_date": sale_dt,
            "subtotal": float(subtotal),
            "discount_amount": float(discount_amount),
            "tax_percent": float(tax_percent),
            "tax_amount": float(tax_amount),
            "total_amount": float(total_amount),
            "amount_paid": float(amount_paid),
            "balance_due": float(balance_due),
            "change_returned": float(change_returned),
            "payment_method": payment_method,
            "payment_status": payment_status,
            "notes": notes,
            "cashier_name": cashier_name,
            "items": sale_items_docs,
            "created_at": sale_dt,
        }
        if client_request_id:
            sale_doc["client_request_id"] = client_request_id

        db.sales.insert_one(sale_doc)

        if cash_applied > Decimal("0.00"):
            pay_code = generate_code("PAY", "payments", "transaction_code", when=sale_dt)
            db.payments.insert_one(
                {
                    "id": next_id("payments", db),
                    "transaction_code": pay_code,
                    "payment_direction": "incoming",
                    "payment_type": "sale_payment",
                    "sale_id": sale_id,
                    "invoice_number": invoice_number,
                    "purchase_id": None,
                    "purchase_number": "",
                    "customer_id": customer["id"] if customer else None,
                    "supplier_id": None,
                    "party_name": customer["name"] if customer else "Walk-in Customer",
                    "amount": float(cash_applied),
                    "tendered_amount": float(cash_tendered),
                    "change_amount": float(change_returned),
                    "payment_method": "cash",
                    "reference_number": "",
                    "payment_date": sale_dt,
                    "notes": f"Cash payment for {invoice_number}",
                    "recorded_by": cashier_name,
                }
            )

        if card_applied > Decimal("0.00"):
            pay_code = generate_code("PAY", "payments", "transaction_code", when=sale_dt)
            db.payments.insert_one(
                {
                    "id": next_id("payments", db),
                    "transaction_code": pay_code,
                    "payment_direction": "incoming",
                    "payment_type": "sale_payment",
                    "sale_id": sale_id,
                    "invoice_number": invoice_number,
                    "purchase_id": None,
                    "purchase_number": "",
                    "customer_id": customer["id"] if customer else None,
                    "supplier_id": None,
                    "party_name": customer["name"] if customer else "Walk-in Customer",
                    "amount": float(card_applied),
                    "tendered_amount": float(card_applied),
                    "change_amount": 0.0,
                    "payment_method": "debit_card",
                    "reference_number": reference_number,
                    "payment_date": sale_dt,
                    "notes": f"Debit card payment for {invoice_number}",
                    "recorded_by": cashier_name,
                }
            )

        if customer:
            new_total_purchases = round_money(to_decimal(customer.get("total_purchases", 0)) + total_amount)
            new_credit = round_money(to_decimal(customer.get("credit_balance", 0)) + balance_due)
            db.customers.update_one(
                {"id": customer["id"]},
                {
                    "$set": {
                        "total_purchases": float(new_total_purchases),
                        "credit_balance": float(new_credit),
                    }
                },
            )

        return sale_doc, False

    except Exception:
        # Compensate any stock deductions if an unexpected error occurs mid-transaction
        for pid, qty in deducted_rollback:
            prod = db.products.find_one({"id": pid})
            if prod:
                restored = round_qty(to_decimal(prod["stock_quantity"]) + qty)
                db.products.update_one({"id": pid}, {"$set": {"stock_quantity": float(restored)}})
        if created_movement_ids:
            db.stock_movements.delete_many({"id": {"$in": created_movement_ids}})
        db.sales.delete_one({"id": sale_id})
        db.payments.delete_many({"sale_id": sale_id})
        raise
