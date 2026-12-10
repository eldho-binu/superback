from datetime import datetime, time
from decimal import Decimal
from flask import Blueprint, jsonify
from pymongo import ASCENDING, DESCENDING
from app.auth import login_required
from app.db import compute_stock_status, get_db
from app.utils.dates import now_local
from app.utils.money import money_to_float, round_money, to_decimal
from app.utils.serializers import serialize_product, serialize_purchase, serialize_sale

dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/api")


@dashboard_bp.get("/dashboard")
@login_required
def get_dashboard():
    db = get_db()
    today = now_local().date()
    start_of_day = datetime.combine(today, time.min)
    end_of_day = datetime.combine(today, time.max)

    today_sales = list(
        db.sales.find({"sale_date": {"$gte": start_of_day, "$lte": end_of_day}})
    )
    today_sales_sum = Decimal("0.00")
    for s in today_sales:
        today_sales_sum = round_money(today_sales_sum + to_decimal(s.get("total_amount", 0)))

    today_cash_payments = list(
        db.payments.find(
            {
                "payment_direction": "incoming",
                "payment_method": "cash",
                "payment_date": {"$gte": start_of_day, "$lte": end_of_day},
            }
        )
    )
    today_cash_collection = Decimal("0.00")
    for p in today_cash_payments:
        today_cash_collection = round_money(today_cash_collection + to_decimal(p.get("amount", 0)))

    cat_map = {c["id"]: c["name"] for c in db.categories.find()}
    sup_map = {s["id"]: s["name"] for s in db.suppliers.find()}

    active_products = list(
        db.products.find(
            {"is_active": True},
            sort=[("stock_quantity", ASCENDING), ("name", ASCENDING)],
        )
    )
    total_products = len(active_products)
    low_stock_items = []
    out_of_stock_count = 0
    for prod in active_products:
        status = compute_stock_status(prod.get("stock_quantity", 0), prod.get("min_stock_level", 0))
        if status in ("Low Stock", "Out of Stock"):
            if status == "Out of Stock":
                out_of_stock_count += 1
            low_stock_items.append(serialize_product(prod, cat_map, sup_map))

    total_customer_credit = Decimal("0.00")
    for c in db.customers.find({"credit_balance": {"$gt": 0}}):
        total_customer_credit = round_money(total_customer_credit + to_decimal(c.get("credit_balance", 0)))

    recent_sales = [
        serialize_sale(s)
        for s in db.sales.find(sort=[("sale_date", DESCENDING), ("id", DESCENDING)]).limit(8)
    ]
    recent_purchases = [
        serialize_purchase(p)
        for p in db.purchases.find(sort=[("purchase_date", DESCENDING), ("id", DESCENDING)]).limit(6)
    ]

    return jsonify(
        {
            "summary": {
                "today_total_sales": money_to_float(today_sales_sum),
                "today_bills_count": len(today_sales),
                "total_products": total_products,
                "low_stock_count": len(low_stock_items),
                "out_of_stock_count": out_of_stock_count,
                "total_customer_credit": money_to_float(total_customer_credit),
                "today_cash_collection": money_to_float(today_cash_collection),
            },
            "recent_sales": recent_sales,
            "low_stock_items": low_stock_items[:12],
            "recent_purchases": recent_purchases,
        }
    )
