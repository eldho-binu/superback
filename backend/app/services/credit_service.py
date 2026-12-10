from decimal import Decimal
from pymongo import ASCENDING
from app.db import get_db, next_id
from app.services.billing_service import generate_code
from app.utils.dates import now_local
from app.utils.money import round_money, to_decimal


def receive_customer_payment(payload: dict) -> tuple[dict, dict]:
    """Record a full, partial, or advance credit payment from a customer."""
    db = get_db()
    customer_id = payload.get("customer_id")
    if not customer_id:
        raise ValueError("Please select a customer.")

    customer = db.customers.find_one({"id": int(customer_id)})
    if not customer:
        raise ValueError("Customer not found.")

    amount = round_money(payload.get("amount"))
    if amount <= Decimal("0.00"):
        raise ValueError("Payment amount must be greater than zero.")

    payment_method = (payload.get("payment_method") or "cash").strip().lower()
    if payment_method not in ("cash", "debit_card", "upi", "bank_transfer"):
        raise ValueError("Invalid payment method.")

    allow_advance = bool(payload.get("allow_advance", False))
    reference_number = (payload.get("reference_number") or "").strip()[:80]
    notes = (payload.get("notes") or "").strip()[:255]
    recorded_by = (payload.get("recorded_by") or "Cashier").strip()[:100]

    current_credit = round_money(customer.get("credit_balance", 0))
    if current_credit == Decimal("0.00") and not allow_advance:
        raise ValueError(f"{customer['name']} has no outstanding credit balance.")

    if amount > current_credit and not allow_advance:
        raise ValueError(
            f"Payment amount (₹{amount}) cannot exceed outstanding credit balance (₹{current_credit})."
        )

    pay_dt = now_local()

    if amount <= current_credit:
        credit_applied = amount
        advance_added = Decimal("0.00")
    else:
        credit_applied = current_credit
        advance_added = round_money(amount - current_credit)

    new_credit = round_money(current_credit - credit_applied)
    new_advance = round_money(to_decimal(customer.get("advance_balance", 0)) + advance_added)

    db.customers.update_one(
        {"id": customer["id"]},
        {
            "$set": {
                "credit_balance": float(new_credit),
                "advance_balance": float(new_advance),
            }
        },
    )
    updated_customer = db.customers.find_one({"id": customer["id"]})

    # FIFO allocation across unpaid/partial sales for this customer
    remaining_to_allocate = credit_applied
    open_sales = list(
        db.sales.find(
            {"customer_id": customer["id"], "balance_due": {"$gt": 0}},
            sort=[("sale_date", ASCENDING), ("id", ASCENDING)],
        )
    )
    linked_sale_id = open_sales[0]["id"] if len(open_sales) == 1 else None
    linked_invoice_no = open_sales[0]["invoice_number"] if len(open_sales) == 1 else ""

    for sale in open_sales:
        if remaining_to_allocate <= Decimal("0.00"):
            break
        sale_due = round_money(sale["balance_due"])
        alloc = min(sale_due, remaining_to_allocate)
        new_paid = round_money(to_decimal(sale["amount_paid"]) + alloc)
        new_due = round_money(sale_due - alloc)
        new_status = "paid" if new_due == Decimal("0.00") else "partial"
        db.sales.update_one(
            {"id": sale["id"]},
            {
                "$set": {
                    "amount_paid": float(new_paid),
                    "balance_due": float(new_due),
                    "payment_status": new_status,
                }
            },
        )
        remaining_to_allocate = round_money(remaining_to_allocate - alloc)

    tx_code = generate_code("PAY", "payments", "transaction_code", when=pay_dt)
    payment = {
        "id": next_id("payments", db),
        "transaction_code": tx_code,
        "payment_direction": "incoming",
        "payment_type": "credit_payment",
        "sale_id": linked_sale_id,
        "invoice_number": linked_invoice_no,
        "purchase_id": None,
        "purchase_number": "",
        "customer_id": customer["id"],
        "supplier_id": None,
        "party_name": customer["name"],
        "amount": float(amount),
        "tendered_amount": float(amount),
        "change_amount": 0.0,
        "payment_method": payment_method,
        "reference_number": reference_number,
        "payment_date": pay_dt,
        "notes": notes
        or (
            "Credit payment received"
            + (f" (includes ₹{advance_added} advance)" if advance_added > 0 else "")
        ),
        "recorded_by": recorded_by,
    }
    db.payments.insert_one(payment)
    return updated_customer, payment
