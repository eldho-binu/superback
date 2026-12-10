import io
import json
import sys
from pathlib import Path
import mongomock
import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app  # noqa: E402


@pytest.fixture()
def flask_app():
    mock_client = mongomock.MongoClient()
    mock_db = mock_client["test_supermarket_db"]
    test_app = create_app(
        test_config={"TESTING": True, "SECRET_KEY": "test-secret"},
        seed_on_start=True,
        mongo_db=mock_db,
    )
    yield test_app


@pytest.fixture()
def client(flask_app):
    return flask_app.test_client()


def login_as(client, username, password):
    return client.post("/api/auth/login", json={"username": username, "password": password})


@pytest.fixture()
def owner_client(flask_app):
    c = flask_app.test_client()
    res = login_as(c, "owner", "owner123")
    assert res.status_code == 200
    return c


def test_auth_login_logout_roles_and_password_change(flask_app):
    c = flask_app.test_client()

    # Protected endpoints require login
    assert c.get("/api/dashboard").status_code == 401
    assert c.get("/api/auth/me").status_code == 401

    # Bad login fails
    bad = login_as(c, "owner", "wrongpass")
    assert bad.status_code == 401

    # Cashier login succeeds and respects role permissions
    cashier_login = login_as(c, "cashier", "cashier123")
    assert cashier_login.status_code == 200
    assert cashier_login.get_json()["user"]["role"] == "Cashier"

    assert c.get("/api/dashboard").status_code == 200
    assert c.get("/api/products").status_code == 200
    assert c.get("/api/reports/sales").status_code == 403  # Owner only
    assert c.delete("/api/products/1").status_code == 403  # Owner only

    # Change own password and re-login
    pw_res = c.post(
        "/api/auth/change-password",
        json={"current_password": "cashier123", "new_password": "newpass123"},
    )
    assert pw_res.status_code == 200
    c.post("/api/auth/logout", json={})
    assert c.get("/api/auth/me").status_code == 401
    assert login_as(c, "cashier", "cashier123").status_code == 401
    assert login_as(c, "cashier", "newpass123").status_code == 200

    # Staff role check
    c.post("/api/auth/logout", json={})
    staff_login = login_as(c, "staff", "staff123")
    assert staff_login.status_code == 200
    assert c.get("/api/purchases").status_code == 200
    assert c.post("/api/sales", json={}).status_code == 403  # Cashier / Owner only

    # Owner can create and deactivate a staff user
    c.post("/api/auth/logout", json={})
    login_as(c, "owner", "owner123")
    new_u = c.post(
        "/api/users",
        json={
            "full_name": "Kiran Rao",
            "username": "kiran",
            "password": "secret123",
            "role": "Cashier",
        },
    )
    assert new_u.status_code == 201
    uid = new_u.get_json()["user"]["id"]

    deact = c.put(f"/api/users/{uid}", json={"is_active": False})
    assert deact.status_code == 200

    c.post("/api/auth/logout", json={})
    assert login_as(c, "kiran", "secret123").status_code == 403

    # Bearer token works without cookies (for separate Vercel frontend/backend hosting)
    token_login = login_as(c, "owner", "owner123").get_json()
    token = token_login["token"]
    c2 = flask_app.test_client()
    assert c2.get("/api/dashboard").status_code == 401
    assert c2.get("/api/dashboard", headers={"Authorization": f"Bearer {token}"}).status_code == 200
    assert c2.get("/api/dashboard", headers={"Authorization": "Bearer invalid.token"}).status_code == 401


def test_00_seed_sample_data_counts(owner_client):
    products = owner_client.get("/api/products").get_json()["products"]
    customers = owner_client.get("/api/customers").get_json()["customers"]
    suppliers = owner_client.get("/api/suppliers").get_json()["suppliers"]
    dashboard = owner_client.get("/api/dashboard").get_json()

    assert len(products) >= 20
    assert len(customers) >= 5
    assert len(suppliers) >= 3
    assert dashboard["summary"]["low_stock_count"] >= 3
    assert dashboard["summary"]["out_of_stock_count"] >= 2
    assert dashboard["summary"]["total_customer_credit"] > 0


def test_01_add_update_and_delete_product(owner_client):
    cats = owner_client.get("/api/categories").get_json()["categories"]
    cat_id = cats[0]["id"]

    resp = owner_client.post(
        "/api/products",
        json={
            "name": "Organic Jaggery Powder (500 g)",
            "barcode": "890999000111",
            "category_id": cat_id,
            "purchase_price": 45.0,
            "selling_price": 60.0,
            "stock_quantity": 25,
            "min_stock_level": 5,
            "unit": "packet",
        },
    )
    assert resp.status_code == 201
    prod = resp.get_json()["product"]
    assert prod["name"] == "Organic Jaggery Powder (500 g)"
    assert prod["stock_quantity"] == 25

    upd = owner_client.put(
        f"/api/products/{prod['id']}",
        json={"selling_price": 65.0, "min_stock_level": 8},
    )
    assert upd.status_code == 200
    assert upd.get_json()["product"]["selling_price"] == 65.0
    assert upd.get_json()["product"]["min_stock_level"] == 8

    d_resp = owner_client.delete(f"/api/products/{prod['id']}")
    assert d_resp.status_code == 200


def test_02_03_04_cash_sale_total_calculation_and_stock_deduction(owner_client):
    rice = owner_client.get("/api/products?search=PRD-002").get_json()["products"][0]
    initial_stock = rice["stock_quantity"]
    sugar = owner_client.get("/api/products?search=PRD-003").get_json()["products"][0]
    sugar_stock = sugar["stock_quantity"]

    resp = owner_client.post(
        "/api/sales",
        json={
            "client_request_id": "test-cash-sale-001",
            "items": [
                {"product_id": rice["id"], "quantity": 2.5},
                {"product_id": sugar["id"], "quantity": 2},
            ],
            "discount_amount": 16.0,
            "tax_percent": 5.0,
            "payment_method": "cash",
            "cash_received": 300.0,
        },
    )
    assert resp.status_code == 201
    sale = resp.get_json()["sale"]
    assert sale["subtotal"] == 246.0
    assert sale["discount_amount"] == 16.0
    assert sale["tax_amount"] == 11.5
    assert sale["total_amount"] == 241.5
    assert sale["amount_paid"] == 241.5
    assert sale["change_returned"] == 58.5
    assert sale["payment_status"] == "paid"

    rice_after = owner_client.get(f"/api/products/{rice['id']}").get_json()["product"]
    sugar_after = owner_client.get(f"/api/products/{sugar['id']}").get_json()["product"]
    assert rice_after["stock_quantity"] == initial_stock - 2.5
    assert sugar_after["stock_quantity"] == sugar_stock - 2

    dup_resp = owner_client.post(
        "/api/sales",
        json={
            "client_request_id": "test-cash-sale-001",
            "items": [{"product_id": rice["id"], "quantity": 2.5}],
            "payment_method": "cash",
            "cash_received": 300.0,
        },
    )
    assert dup_resp.status_code == 200
    assert dup_resp.get_json()["duplicate_prevented"] is True
    rice_after_dup = owner_client.get(f"/api/products/{rice['id']}").get_json()["product"]
    assert rice_after_dup["stock_quantity"] == initial_stock - 2.5


def test_05_debit_card_and_split_payments(owner_client):
    rice = owner_client.get("/api/products?search=PRD-001").get_json()["products"][0]
    resp = owner_client.post(
        "/api/sales",
        json={
            "items": [{"product_id": rice["id"], "quantity": 2}],
            "payment_method": "debit_card",
            "card_amount": 230.0,
            "reference_number": "POS-998877",
        },
    )
    assert resp.status_code == 201
    sale = resp.get_json()["sale"]
    assert sale["payment_method"] == "debit_card"
    assert sale["payment_status"] == "paid"
    assert sale["payments"][0]["reference_number"] == "POS-998877"

    split_resp = owner_client.post(
        "/api/sales",
        json={
            "items": [{"product_id": rice["id"], "quantity": 2}],
            "payment_method": "split",
            "cash_received": 100.0,
            "card_amount": 130.0,
            "reference_number": "POS-112233",
        },
    )
    assert split_resp.status_code == 201
    split_sale = split_resp.get_json()["sale"]
    assert split_sale["amount_paid"] == 230.0
    assert len(split_sale["payments"]) == 2


def test_06_07_credit_sale_and_receiving_customer_credit_payments(owner_client):
    cust = owner_client.post(
        "/api/customers",
        json={"name": "Anand Krishnan", "phone": "9988776655", "address": "JP Nagar"},
    ).get_json()["customer"]

    rice = owner_client.get("/api/products?search=PRD-002").get_json()["products"][0]
    bad_credit = owner_client.post(
        "/api/sales",
        json={
            "items": [{"product_id": rice["id"], "quantity": 10}],
            "payment_method": "credit",
        },
    )
    assert bad_credit.status_code == 400

    dal = owner_client.get("/api/products?search=PRD-005").get_json()["products"][0]
    sale_resp = owner_client.post(
        "/api/sales",
        json={
            "customer_id": cust["id"],
            "items": [{"product_id": dal["id"], "quantity": 12.5}],
            "payment_method": "credit",
            "cash_received": 500.0,
        },
    )
    assert sale_resp.status_code == 201
    sale = sale_resp.get_json()["sale"]
    assert sale["total_amount"] == 2000.0
    assert sale["amount_paid"] == 500.0
    assert sale["balance_due"] == 1500.0
    assert sale["payment_status"] == "partial"

    cust_after_sale = owner_client.get(f"/api/customers/{cust['id']}").get_json()["customer"]
    assert cust_after_sale["credit_balance"] == 1500.0

    overpay = owner_client.post(
        "/api/credit/pay",
        json={"customer_id": cust["id"], "amount": 2000.0, "payment_method": "cash"},
    )
    assert overpay.status_code == 400

    pay_resp = owner_client.post(
        "/api/credit/pay",
        json={"customer_id": cust["id"], "amount": 1000.0, "payment_method": "cash"},
    )
    assert pay_resp.status_code == 201
    assert pay_resp.get_json()["customer"]["credit_balance"] == 500.0

    inv_after = owner_client.get(f"/api/sales/{sale['id']}").get_json()["sale"]
    assert inv_after["balance_due"] == 500.0
    assert inv_after["amount_paid"] == 1500.0


def test_08_09_purchases_and_stock_updates(owner_client):
    supplier = owner_client.get("/api/suppliers").get_json()["suppliers"][0]
    coffee = owner_client.get("/api/products?search=PRD-014").get_json()["products"][0]
    assert coffee["stock_quantity"] == 0

    po_resp = owner_client.post(
        "/api/purchases",
        json={
            "supplier_id": supplier["id"],
            "supplier_invoice_no": "INV-SUP-900",
            "status": "ordered",
            "amount_paid": 500.0,
            "items": [{"product_id": coffee["id"], "quantity": 12, "purchase_price": 160.0}],
        },
    )
    assert po_resp.status_code == 201
    po = po_resp.get_json()["purchase"]
    assert po["total_amount"] == 1920.0
    assert po["balance_due"] == 1420.0
    assert po["payment_status"] == "partial"

    coffee_still_zero = owner_client.get(f"/api/products/{coffee['id']}").get_json()["product"]
    assert coffee_still_zero["stock_quantity"] == 0

    recv_resp = owner_client.post(f"/api/purchases/{po['id']}/receive", json={})
    assert recv_resp.status_code == 200
    coffee_restocked = owner_client.get(f"/api/products/{coffee['id']}").get_json()["product"]
    assert coffee_restocked["stock_quantity"] == 12

    sup_pay = owner_client.post(
        f"/api/purchases/{po['id']}/pay",
        json={"amount": 1420.0, "payment_method": "bank_transfer", "reference_number": "NEFT-77"},
    )
    assert sup_pay.status_code == 201
    assert sup_pay.get_json()["purchase"]["payment_status"] == "paid"
    assert sup_pay.get_json()["purchase"]["balance_due"] == 0.0


def test_11_12_13_14_inventory_alerts_reports_history_and_backup(owner_client):
    inv = owner_client.get("/api/inventory?status=alerts").get_json()
    assert inv["summary"]["low_stock_count"] > 0
    assert all(i["stock_status"] in ("Low Stock", "Out of Stock") for i in inv["items"])

    water = owner_client.get("/api/products?search=PRD-016").get_json()["products"][0]
    adj = owner_client.post(
        "/api/inventory/adjust",
        json={
            "product_id": water["id"],
            "adjustment_type": "remove",
            "quantity": 2,
            "reason": "Damaged bottles",
        },
    )
    assert adj.status_code == 201
    assert adj.get_json()["product"]["stock_quantity"] == water["stock_quantity"] - 2

    rep = owner_client.get("/api/reports/sales?period=week").get_json()
    assert rep["summary"]["total_bills"] >= 5
    assert rep["summary"]["total_sales_amount"] > 0
    assert len(rep["best_selling_products"]) > 0

    csv_resp = owner_client.get("/api/reports/sales/export?period=week")
    assert csv_resp.status_code == 200
    assert "Invoice Number" in csv_resp.get_data(as_text=True)

    sales_list = owner_client.get("/api/sales?search=INV-").get_json()["sales"]
    assert len(sales_list) >= 1
    inv_detail = owner_client.get(f"/api/sales/{sales_list[0]['id']}").get_json()
    assert len(inv_detail["sale"]["items"]) >= 1
    assert "supermarket_name" in inv_detail["store"]

    pay_hist = owner_client.get("/api/payments").get_json()["payments"]
    assert len(pay_hist) >= 1

    # MongoDB JSON backup & restore
    backup_resp = owner_client.get("/api/backup")
    assert backup_resp.status_code == 200
    backup_bytes = backup_resp.data
    backup_json = json.loads(backup_bytes.decode("utf-8"))
    assert backup_json["database_type"] == "mongodb"
    assert len(backup_json["collections"]["products"]) >= 20

    restore_resp = owner_client.post(
        "/api/restore",
        data={"file": (io.BytesIO(backup_bytes), "backup.json")},
        content_type="multipart/form-data",
    )
    assert restore_resp.status_code == 200


def test_15_invalid_inputs_and_insufficient_stock_atomicity(owner_client):
    cats = owner_client.get("/api/categories").get_json()["categories"]
    bad_prod = owner_client.post(
        "/api/products",
        json={
            "name": "Invalid Price Item",
            "category_id": cats[0]["id"],
            "purchase_price": -10,
            "selling_price": 20,
            "stock_quantity": 5,
        },
    )
    assert bad_prod.status_code == 400

    rice = owner_client.get("/api/products?search=PRD-002").get_json()["products"][0]
    butter = owner_client.get("/api/products?search=PRD-009").get_json()["products"][0]
    rice_before = rice["stock_quantity"]

    fail_sale = owner_client.post(
        "/api/sales",
        json={
            "items": [
                {"product_id": rice["id"], "quantity": 5},
                {"product_id": butter["id"], "quantity": 999},
            ],
            "payment_method": "cash",
            "cash_received": 99999,
        },
    )
    assert fail_sale.status_code == 400
    assert "Insufficient stock" in fail_sale.get_json()["error"]

    rice_after = owner_client.get(f"/api/products/{rice['id']}").get_json()["product"]
    assert rice_after["stock_quantity"] == rice_before
