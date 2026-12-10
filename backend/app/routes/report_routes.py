import csv
import io
from collections import defaultdict
from datetime import datetime, time, timedelta
from decimal import Decimal
from flask import Blueprint, Response, jsonify, request
from pymongo import ASCENDING
from app.auth import roles_required
from app.db import get_db
from app.utils.dates import now_local
from app.utils.money import money_to_float, qty_to_number, round_money, round_qty, to_decimal
from app.utils.serializers import serialize_sale

report_bp = Blueprint("reports", __name__, url_prefix="/api")


def _resolve_date_range():
    period = (request.args.get("period") or "today").strip().lower()
    today = now_local().date()

    if period == "today":
        start_d, end_d = today, today
    elif period == "yesterday":
        start_d = today - timedelta(days=1)
        end_d = start_d
    elif period == "week":
        start_d = today - timedelta(days=6)
        end_d = today
    elif period == "month":
        start_d = today.replace(day=1)
        end_d = today
    elif period == "custom":
        s_str = request.args.get("start_date", "")
        e_str = request.args.get("end_date", "")
        if not s_str or not e_str:
            raise ValueError("Start date and end date are required for custom date range.")
        start_d = datetime.strptime(s_str, "%Y-%m-%d").date()
        end_d = datetime.strptime(e_str, "%Y-%m-%d").date()
        if end_d < start_d:
            raise ValueError("End date cannot be earlier than start date.")
    else:
        raise ValueError("Invalid report period.")

    return period, start_d, end_d, datetime.combine(start_d, time.min), datetime.combine(end_d, time.max)


@report_bp.get("/reports/sales")
@roles_required("Owner")
def sales_report():
    db = get_db()
    try:
        period, start_d, end_d, start_dt, end_dt = _resolve_date_range()
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    sales = list(
        db.sales.find(
            {"sale_date": {"$gte": start_dt, "$lte": end_dt}},
            sort=[("sale_date", ASCENDING), ("id", ASCENDING)],
        )
    )
    payments = list(
        db.payments.find(
            {
                "payment_direction": "incoming",
                "payment_date": {"$gte": start_dt, "$lte": end_dt},
            }
        )
    )

    total_sales_amount = Decimal("0.00")
    total_discount = Decimal("0.00")
    total_tax = Decimal("0.00")
    credit_sales_outstanding = Decimal("0.00")

    daily_map = defaultdict(lambda: {"sales_amount": Decimal("0.00"), "bills_count": 0})
    product_stats = {}

    for s in sales:
        total_sales_amount = round_money(total_sales_amount + to_decimal(s["total_amount"]))
        total_discount = round_money(total_discount + to_decimal(s.get("discount_amount", 0)))
        total_tax = round_money(total_tax + to_decimal(s.get("tax_amount", 0)))
        credit_sales_outstanding = round_money(credit_sales_outstanding + to_decimal(s.get("balance_due", 0)))

        day_key = s["sale_date"].strftime("%Y-%m-%d")
        daily_map[day_key]["sales_amount"] = round_money(
            daily_map[day_key]["sales_amount"] + to_decimal(s["total_amount"])
        )
        daily_map[day_key]["bills_count"] += 1

        for item in s.get("items", []):
            pid = item["product_id"]
            if pid not in product_stats:
                product_stats[pid] = {
                    "product_id": pid,
                    "product_name": item["product_name"],
                    "unit": item["unit"],
                    "total_qty": Decimal("0.000"),
                    "total_revenue": Decimal("0.00"),
                }
            product_stats[pid]["total_qty"] = round_qty(product_stats[pid]["total_qty"] + to_decimal(item["quantity"]))
            product_stats[pid]["total_revenue"] = round_money(product_stats[pid]["total_revenue"] + to_decimal(item["total_price"]))

    cash_collections = Decimal("0.00")
    debit_card_collections = Decimal("0.00")
    credit_collections = Decimal("0.00")

    for p in payments:
        amt = to_decimal(p["amount"])
        if p["payment_method"] == "cash":
            cash_collections = round_money(cash_collections + amt)
        elif p["payment_method"] == "debit_card":
            debit_card_collections = round_money(debit_card_collections + amt)
        if p["payment_type"] == "credit_payment":
            credit_collections = round_money(credit_collections + amt)

    daily_breakdown = []
    cur = start_d
    while cur <= end_d:
        key = cur.strftime("%Y-%m-%d")
        entry = daily_map[key]
        daily_breakdown.append(
            {
                "date": key,
                "label": cur.strftime("%d %b"),
                "sales_amount": money_to_float(entry["sales_amount"]),
                "bills_count": entry["bills_count"],
            }
        )
        cur += timedelta(days=1)

    best_selling = [
        {
            "product_id": row["product_id"],
            "product_name": row["product_name"],
            "unit": row["unit"],
            "total_quantity": qty_to_number(row["total_qty"]),
            "total_revenue": money_to_float(row["total_revenue"]),
        }
        for row in sorted(product_stats.values(), key=lambda r: r["total_revenue"], reverse=True)[:10]
    ]

    total_outstanding_credit = Decimal("0.00")
    for c in db.customers.find({"credit_balance": {"$gt": 0}}):
        total_outstanding_credit = round_money(total_outstanding_credit + to_decimal(c.get("credit_balance", 0)))

    return jsonify(
        {
            "period": period,
            "start_date": start_d.isoformat(),
            "end_date": end_d.isoformat(),
            "summary": {
                "total_sales_amount": money_to_float(total_sales_amount),
                "total_bills": len(sales),
                "total_discount": money_to_float(total_discount),
                "total_tax": money_to_float(total_tax),
                "cash_collections": money_to_float(cash_collections),
                "debit_card_collections": money_to_float(debit_card_collections),
                "credit_sales_amount": money_to_float(credit_sales_outstanding),
                "credit_collections": money_to_float(credit_collections),
                "outstanding_customer_credit": money_to_float(total_outstanding_credit),
            },
            "daily_breakdown": daily_breakdown,
            "best_selling_products": best_selling,
            "sales": [serialize_sale(s) for s in reversed(sales)],
        }
    )


@report_bp.get("/reports/sales/export")
@roles_required("Owner")
def export_sales_csv():
    db = get_db()
    try:
        period, start_d, end_d, start_dt, end_dt = _resolve_date_range()
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    sales = list(
        db.sales.find(
            {"sale_date": {"$gte": start_dt, "$lte": end_dt}},
            sort=[("sale_date", -1), ("id", -1)],
        )
    )

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Invoice Number",
            "Date & Time",
            "Customer",
            "Subtotal (INR)",
            "Discount (INR)",
            "Tax (INR)",
            "Total Amount (INR)",
            "Amount Paid (INR)",
            "Balance Due (INR)",
            "Payment Method",
            "Payment Status",
            "Cashier",
        ]
    )
    for s in sales:
        writer.writerow(
            [
                s["invoice_number"],
                s["sale_date"].strftime("%Y-%m-%d %H:%M:%S"),
                s["customer_name"],
                f"{money_to_float(s['subtotal']):.2f}",
                f"{money_to_float(s.get('discount_amount', 0)):.2f}",
                f"{money_to_float(s.get('tax_amount', 0)):.2f}",
                f"{money_to_float(s['total_amount']):.2f}",
                f"{money_to_float(s['amount_paid']):.2f}",
                f"{money_to_float(s['balance_due']):.2f}",
                s["payment_method"],
                s["payment_status"],
                s.get("cashier_name", "Cashier"),
            ]
        )

    filename = f"sales_report_{start_d.isoformat()}_to_{end_d.isoformat()}.csv"
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
