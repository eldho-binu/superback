from datetime import timedelta
from app.auth import hash_password
from app.db import get_db, next_id
from app.routes.settings_routes import DEFAULT_SETTINGS
from app.utils.dates import now_local


def seed_sample_data(force: bool = False, db=None) -> bool:
    """Populate realistic Indian supermarket sample data and staff accounts into MongoDB."""
    target_db = db if db is not None else get_db()
    if not force and target_db.products.find_one() is not None:
        # Ensure at least default users & settings exist even if products already exist
        if target_db.users.count_documents({}) == 0:
            _seed_users(target_db, now_local())
        return False

    now = now_local()
    yesterday = now - timedelta(days=1)
    two_days_ago = now - timedelta(days=2)

    if force:
        for col in (
            "categories",
            "suppliers",
            "products",
            "customers",
            "sales",
            "payments",
            "purchases",
            "stock_movements",
            "users",
            "settings",
            "counters",
        ):
            target_db[col].delete_many({})

    if target_db.users.count_documents({}) == 0:
        _seed_users(target_db, two_days_ago)

    for key, value in DEFAULT_SETTINGS.items():
        if not target_db.settings.find_one({"key": key}):
            target_db.settings.insert_one({"key": key, "value": value, "updated_at": now})

    # Categories
    cat_specs = [
        ("Groceries & Staples", "Rice, flour, sugar, pulses, and cooking essentials"),
        ("Dairy & Bakery", "Milk, butter, curd, and bread"),
        ("Snacks & Beverages", "Tea, coffee, biscuits, noodles, and drinks"),
        ("Personal Care", "Soap, shampoo, toothpaste, and hygiene items"),
        ("Household & Cleaning", "Detergents, dishwash, and home care"),
        ("Spices & Masalas", "Salt, chilli powder, turmeric, and spices"),
    ]
    categories = {}
    for name, desc in cat_specs:
        doc = {
            "id": next_id("categories", target_db),
            "name": name,
            "description": desc,
            "created_at": two_days_ago,
        }
        target_db.categories.insert_one(doc)
        categories[name] = doc

    # Suppliers (4)
    supplier_specs = [
        ("Sri Lakshmi Wholesale Traders", "Venkatesh Rao", "9845011223", "lakshmi.traders@example.com", "APMC Yard, Yeshwanthpur, Bengaluru", "29AABCS1234D1Z1"),
        ("Metro Agro Foods Pvt Ltd", "Anil Sharma", "9880122334", "orders@metroagro.example.com", "Peenya Industrial Area, Bengaluru", "29AAACM5678E1Z2"),
        ("Kaveri Dairy & Beverages", "Prakash Gowda", "9900233445", "supply@kaveridairy.example.com", "Dairy Circle, Koramangala, Bengaluru", "29AAACK9012F1Z3"),
        ("Swastik FMCG Distributors", "Deepak Jain", "9740344556", "sales@swastikfmcg.example.com", "Chickpet Main Road, Bengaluru", "29AAACS3456G1Z4"),
    ]
    suppliers = {}
    for name, contact, phone, email, addr, gst in supplier_specs:
        doc = {
            "id": next_id("suppliers", target_db),
            "name": name,
            "contact_person": contact,
            "phone": phone,
            "email": email,
            "address": addr,
            "gst_number": gst,
            "created_at": two_days_ago,
        }
        target_db.suppliers.insert_one(doc)
        suppliers[name] = doc

    # Products (24)
    product_specs = [
        ("PRD-001", "India Gate Basmati Rice (1 kg)", "890123400001", "Groceries & Staples", "Sri Lakshmi Wholesale Traders", 95.0, 115.0, 45.0, 10.0, "kg"),
        ("PRD-002", "Sona Masoori Rice (1 kg)", "890123400002", "Groceries & Staples", "Sri Lakshmi Wholesale Traders", 48.0, 60.0, 80.0, 20.0, "kg"),
        ("PRD-003", "Refined Sugar (1 kg)", "890123400003", "Groceries & Staples", "Sri Lakshmi Wholesale Traders", 40.0, 48.0, 35.0, 10.0, "kg"),
        ("PRD-004", "Aashirvaad Whole Wheat Atta (5 kg)", "890123400004", "Groceries & Staples", "Metro Agro Foods Pvt Ltd", 210.0, 255.0, 18.0, 6.0, "packet"),
        ("PRD-005", "Toor Dal Premium (1 kg)", "890123400005", "Groceries & Staples", "Sri Lakshmi Wholesale Traders", 135.0, 160.0, 28.0, 8.0, "kg"),
        ("PRD-006", "Fortune Sunflower Oil (1 L)", "890123400006", "Groceries & Staples", "Metro Agro Foods Pvt Ltd", 125.0, 145.0, 24.0, 8.0, "litre"),
        ("PRD-007", "Mustard Oil Kachi Ghani (1 L)", "890123400007", "Groceries & Staples", "Metro Agro Foods Pvt Ltd", 145.0, 170.0, 0.0, 5.0, "litre"),
        ("PRD-008", "Amul Taaza Toned Milk (1 L)", "890123400008", "Dairy & Bakery", "Kaveri Dairy & Beverages", 52.0, 60.0, 22.0, 10.0, "packet"),
        ("PRD-009", "Amul Pasteurised Butter (100 g)", "890123400009", "Dairy & Bakery", "Kaveri Dairy & Beverages", 48.0, 56.0, 2.0, 10.0, "packet"),
        ("PRD-010", "Nandini Fresh Curd (500 g)", "890123400010", "Dairy & Bakery", "Kaveri Dairy & Beverages", 24.0, 30.0, 16.0, 6.0, "packet"),
        ("PRD-011", "Britannia Good Day Cashew (200 g)", "890123400011", "Snacks & Beverages", "Swastik FMCG Distributors", 32.0, 40.0, 30.0, 8.0, "packet"),
        ("PRD-012", "Parle-G Gold Biscuits (250 g)", "890123400012", "Snacks & Beverages", "Swastik FMCG Distributors", 20.0, 25.0, 42.0, 12.0, "packet"),
        ("PRD-013", "Tata Tea Gold (500 g)", "890123400013", "Snacks & Beverages", "Swastik FMCG Distributors", 235.0, 275.0, 3.0, 8.0, "packet"),
        ("PRD-014", "Bru Instant Coffee (100 g)", "890123400014", "Snacks & Beverages", "Swastik FMCG Distributors", 165.0, 195.0, 0.0, 6.0, "bottle"),
        ("PRD-015", "Maggi 2-Minute Noodles (4-Pack)", "890123400015", "Snacks & Beverages", "Metro Agro Foods Pvt Ltd", 48.0, 56.0, 25.0, 8.0, "packet"),
        ("PRD-016", "Bisleri Mineral Water (1 L)", "890123400016", "Snacks & Beverages", "Kaveri Dairy & Beverages", 14.0, 20.0, 48.0, 12.0, "bottle"),
        ("PRD-017", "Lux Velvet Touch Soap (150 g)", "890123400017", "Personal Care", "Swastik FMCG Distributors", 34.0, 42.0, 32.0, 10.0, "piece"),
        ("PRD-018", "Clinic Plus Strong Shampoo (340 ml)", "890123400018", "Personal Care", "Swastik FMCG Distributors", 175.0, 210.0, 14.0, 5.0, "bottle"),
        ("PRD-019", "Colgate Strong Teeth (200 g)", "890123400019", "Personal Care", "Swastik FMCG Distributors", 95.0, 115.0, 5.0, 8.0, "piece"),
        ("PRD-020", "Dettol Original Handwash (200 ml)", "890123400020", "Personal Care", "Swastik FMCG Distributors", 82.0, 99.0, 12.0, 5.0, "bottle"),
        ("PRD-021", "Surf Excel Easy Wash (1 kg)", "890123400021", "Household & Cleaning", "Swastik FMCG Distributors", 118.0, 138.0, 4.0, 10.0, "packet"),
        ("PRD-022", "Vim Dishwash Gel (500 ml)", "890123400022", "Household & Cleaning", "Swastik FMCG Distributors", 92.0, 110.0, 15.0, 5.0, "bottle"),
        ("PRD-023", "Tata Salt Iodized (1 kg)", "890123400023", "Spices & Masalas", "Metro Agro Foods Pvt Ltd", 22.0, 28.0, 50.0, 15.0, "packet"),
        ("PRD-024", "Everest Kashmiri Lal Chilli (100 g)", "890123400024", "Spices & Masalas", "Metro Agro Foods Pvt Ltd", 68.0, 85.0, 19.0, 6.0, "packet"),
    ]

    products = {}
    for code, name, barcode, cat_name, sup_name, p_price, s_price, qty, min_qty, unit in product_specs:
        prod = {
            "id": next_id("products", target_db),
            "product_code": code,
            "name": name,
            "barcode": barcode,
            "category_id": categories[cat_name]["id"],
            "category_name": cat_name,
            "supplier_id": suppliers[sup_name]["id"],
            "supplier_name": sup_name,
            "purchase_price": p_price,
            "selling_price": s_price,
            "stock_quantity": qty,
            "min_stock_level": min_qty,
            "unit": unit,
            "is_active": True,
            "date_added": two_days_ago,
            "updated_at": two_days_ago,
        }
        target_db.products.insert_one(prod)
        products[code] = prod

        if qty > 0:
            target_db.stock_movements.insert_one(
                {
                    "id": next_id("stock_movements", target_db),
                    "product_id": prod["id"],
                    "product_code": code,
                    "product_name": name,
                    "unit": unit,
                    "movement_type": "opening_stock",
                    "quantity_change": qty,
                    "previous_stock": 0.0,
                    "new_stock": qty,
                    "reference_type": "manual",
                    "reference_id": None,
                    "reference_code": code,
                    "reason": "Initial supermarket inventory setup",
                    "created_by": "Ramesh Kumar",
                    "created_at": two_days_ago,
                }
            )

    # Customers (6)
    cust_specs = [
        ("CUST-001", "Rajeshwari Sharma", "9845110001", "12th Cross, Malleswaram, Bengaluru"),
        ("CUST-002", "Suresh Babu", "9845110002", "4th Block, Jayanagar, Bengaluru"),
        ("CUST-003", "Meenakshi Iyer", "9845110003", "80 Feet Road, Indiranagar, Bengaluru"),
        ("CUST-004", "Abdul Rahman", "9845110004", "Frazer Town, Bengaluru"),
        ("CUST-005", "Kavitha Nair", "9845110005", "HSR Layout Sector 2, Bengaluru"),
        ("CUST-006", "Mohan Das", "9845110006", "Basavanagudi, Bengaluru"),
    ]
    customers = {}
    for code, name, phone, addr in cust_specs:
        c = {
            "id": next_id("customers", target_db),
            "customer_code": code,
            "name": name,
            "phone": phone,
            "address": addr,
            "credit_balance": 0.0,
            "advance_balance": 0.0,
            "total_purchases": 0.0,
            "created_at": two_days_ago,
        }
        target_db.customers.insert_one(c)
        customers[code] = c

    # Purchases
    po1_id = next_id("purchases", target_db)
    po1_num = f"PO-{yesterday.strftime('%Y%m%d')}-0001"
    target_db.purchases.insert_one(
        {
            "id": po1_id,
            "purchase_number": po1_num,
            "supplier_id": suppliers["Sri Lakshmi Wholesale Traders"]["id"],
            "supplier_name": "Sri Lakshmi Wholesale Traders",
            "supplier_invoice_no": "SLW-8841",
            "purchase_date": yesterday,
            "total_amount": 4420.0,
            "amount_paid": 4420.0,
            "balance_due": 0.0,
            "payment_status": "paid",
            "status": "received",
            "notes": "Monthly rice and dal restock",
            "items": [
                {"product_id": products["PRD-001"]["id"], "product_code": "PRD-001", "product_name": products["PRD-001"]["name"], "unit": "kg", "quantity": 20.0, "purchase_price": 95.0, "total_price": 1900.0},
                {"product_id": products["PRD-002"]["id"], "product_code": "PRD-002", "product_name": products["PRD-002"]["name"], "unit": "kg", "quantity": 30.0, "purchase_price": 48.0, "total_price": 1440.0},
                {"product_id": products["PRD-005"]["id"], "product_code": "PRD-005", "product_name": products["PRD-005"]["name"], "unit": "kg", "quantity": 8.0, "purchase_price": 135.0, "total_price": 1080.0},
            ],
            "created_at": yesterday,
        }
    )
    target_db.payments.insert_one(
        {
            "id": next_id("payments", target_db),
            "transaction_code": f"PAY-{yesterday.strftime('%Y%m%d')}-0001",
            "payment_direction": "outgoing",
            "payment_type": "purchase_payment",
            "sale_id": None,
            "invoice_number": "",
            "purchase_id": po1_id,
            "purchase_number": po1_num,
            "customer_id": None,
            "supplier_id": suppliers["Sri Lakshmi Wholesale Traders"]["id"],
            "party_name": "Sri Lakshmi Wholesale Traders",
            "amount": 4420.0,
            "tendered_amount": 4420.0,
            "change_amount": 0.0,
            "payment_method": "bank_transfer",
            "reference_number": "NEFT-884102",
            "payment_date": yesterday,
            "notes": f"Full payment for {po1_num}",
            "recorded_by": "Ramesh Kumar",
        }
    )

    po2_id = next_id("purchases", target_db)
    po2_num = f"PO-{now.strftime('%Y%m%d')}-0001"
    target_db.purchases.insert_one(
        {
            "id": po2_id,
            "purchase_number": po2_num,
            "supplier_id": suppliers["Swastik FMCG Distributors"]["id"],
            "supplier_name": "Swastik FMCG Distributors",
            "supplier_invoice_no": "SWF-3092",
            "purchase_date": now - timedelta(hours=3),
            "total_amount": 2570.0,
            "amount_paid": 1500.0,
            "balance_due": 1070.0,
            "payment_status": "partial",
            "status": "received",
            "notes": "FMCG restock partial payment",
            "items": [
                {"product_id": products["PRD-018"]["id"], "product_code": "PRD-018", "product_name": products["PRD-018"]["name"], "unit": "bottle", "quantity": 10.0, "purchase_price": 175.0, "total_price": 1750.0},
                {"product_id": products["PRD-020"]["id"], "product_code": "PRD-020", "product_name": products["PRD-020"]["name"], "unit": "bottle", "quantity": 10.0, "purchase_price": 82.0, "total_price": 820.0},
            ],
            "created_at": now - timedelta(hours=3),
        }
    )
    target_db.payments.insert_one(
        {
            "id": next_id("payments", target_db),
            "transaction_code": f"PAY-{now.strftime('%Y%m%d')}-0001",
            "payment_direction": "outgoing",
            "payment_type": "purchase_payment",
            "sale_id": None,
            "invoice_number": "",
            "purchase_id": po2_id,
            "purchase_number": po2_num,
            "customer_id": None,
            "supplier_id": suppliers["Swastik FMCG Distributors"]["id"],
            "party_name": "Swastik FMCG Distributors",
            "amount": 1500.0,
            "tendered_amount": 1500.0,
            "change_amount": 0.0,
            "payment_method": "cash",
            "reference_number": "",
            "payment_date": now - timedelta(hours=3),
            "notes": f"Partial cash payment for {po2_num}",
            "recorded_by": "Ramesh Kumar",
        }
    )

    # Yesterday Sale 1 (Cash)
    s1_id = next_id("sales", target_db)
    s1_inv = f"INV-{yesterday.strftime('%Y%m%d')}-0001"
    target_db.sales.insert_one(
        {
            "id": s1_id,
            "invoice_number": s1_inv,
            "customer_id": None,
            "customer_name": "Walk-in Customer",
            "customer_phone": "",
            "sale_date": yesterday,
            "subtotal": 520.0,
            "discount_amount": 0.0,
            "tax_percent": 0.0,
            "tax_amount": 0.0,
            "total_amount": 520.0,
            "amount_paid": 520.0,
            "balance_due": 0.0,
            "change_returned": 80.0,
            "payment_method": "cash",
            "payment_status": "paid",
            "notes": "",
            "cashier_name": "Sunita Devi",
            "items": [
                {"product_id": products["PRD-001"]["id"], "product_code": "PRD-001", "product_name": products["PRD-001"]["name"], "unit": "kg", "quantity": 2.0, "unit_price": 115.0, "total_price": 230.0},
                {"product_id": products["PRD-006"]["id"], "product_code": "PRD-006", "product_name": products["PRD-006"]["name"], "unit": "litre", "quantity": 2.0, "unit_price": 145.0, "total_price": 290.0},
            ],
            "created_at": yesterday,
        }
    )
    target_db.payments.insert_one(
        {
            "id": next_id("payments", target_db),
            "transaction_code": f"PAY-{yesterday.strftime('%Y%m%d')}-0002",
            "payment_direction": "incoming",
            "payment_type": "sale_payment",
            "sale_id": s1_id,
            "invoice_number": s1_inv,
            "purchase_id": None,
            "purchase_number": "",
            "customer_id": None,
            "supplier_id": None,
            "party_name": "Walk-in Customer",
            "amount": 520.0,
            "tendered_amount": 600.0,
            "change_amount": 80.0,
            "payment_method": "cash",
            "reference_number": "",
            "payment_date": yesterday,
            "notes": f"Cash payment for {s1_inv}",
            "recorded_by": "Sunita Devi",
        }
    )

    # Yesterday Sale 2 (Credit Sale: 2000 total, 500 paid, 1500 credit)
    c1 = customers["CUST-001"]
    s2_id = next_id("sales", target_db)
    s2_inv = f"INV-{yesterday.strftime('%Y%m%d')}-0002"
    target_db.sales.insert_one(
        {
            "id": s2_id,
            "invoice_number": s2_inv,
            "customer_id": c1["id"],
            "customer_name": c1["name"],
            "customer_phone": c1["phone"],
            "sale_date": yesterday + timedelta(hours=2),
            "subtotal": 2000.0,
            "discount_amount": 0.0,
            "tax_percent": 0.0,
            "tax_amount": 0.0,
            "total_amount": 2000.0,
            "amount_paid": 500.0,
            "balance_due": 1500.0,
            "change_returned": 0.0,
            "payment_method": "credit",
            "payment_status": "partial",
            "notes": "Monthly groceries on credit",
            "cashier_name": "Sunita Devi",
            "items": [
                {"product_id": products["PRD-004"]["id"], "product_code": "PRD-004", "product_name": products["PRD-004"]["name"], "unit": "packet", "quantity": 4.0, "unit_price": 255.0, "total_price": 1020.0},
                {"product_id": products["PRD-005"]["id"], "product_code": "PRD-005", "product_name": products["PRD-005"]["name"], "unit": "kg", "quantity": 5.0, "unit_price": 160.0, "total_price": 800.0},
                {"product_id": products["PRD-002"]["id"], "product_code": "PRD-002", "product_name": products["PRD-002"]["name"], "unit": "kg", "quantity": 3.0, "unit_price": 60.0, "total_price": 180.0},
            ],
            "created_at": yesterday + timedelta(hours=2),
        }
    )
    target_db.customers.update_one(
        {"id": c1["id"]},
        {"$set": {"total_purchases": 2000.0, "credit_balance": 1500.0}},
    )
    target_db.payments.insert_one(
        {
            "id": next_id("payments", target_db),
            "transaction_code": f"PAY-{yesterday.strftime('%Y%m%d')}-0003",
            "payment_direction": "incoming",
            "payment_type": "sale_payment",
            "sale_id": s2_id,
            "invoice_number": s2_inv,
            "purchase_id": None,
            "purchase_number": "",
            "customer_id": c1["id"],
            "supplier_id": None,
            "party_name": c1["name"],
            "amount": 500.0,
            "tendered_amount": 500.0,
            "change_amount": 0.0,
            "payment_method": "cash",
            "reference_number": "",
            "payment_date": yesterday + timedelta(hours=2),
            "notes": f"Initial cash payment for {s2_inv}",
            "recorded_by": "Sunita Devi",
        }
    )

    # Today Sale 3 (Debit Card)
    c3 = customers["CUST-003"]
    s3_id = next_id("sales", target_db)
    s3_inv = f"INV-{now.strftime('%Y%m%d')}-0001"
    target_db.sales.insert_one(
        {
            "id": s3_id,
            "invoice_number": s3_inv,
            "customer_id": c3["id"],
            "customer_name": c3["name"],
            "customer_phone": c3["phone"],
            "sale_date": now - timedelta(hours=2),
            "subtotal": 695.0,
            "discount_amount": 15.0,
            "tax_percent": 0.0,
            "tax_amount": 0.0,
            "total_amount": 680.0,
            "amount_paid": 680.0,
            "balance_due": 0.0,
            "change_returned": 0.0,
            "payment_method": "debit_card",
            "payment_status": "paid",
            "notes": "",
            "cashier_name": "Sunita Devi",
            "items": [
                {"product_id": products["PRD-013"]["id"], "product_code": "PRD-013", "product_name": products["PRD-013"]["name"], "unit": "packet", "quantity": 1.0, "unit_price": 275.0, "total_price": 275.0},
                {"product_id": products["PRD-018"]["id"], "product_code": "PRD-018", "product_name": products["PRD-018"]["name"], "unit": "bottle", "quantity": 2.0, "unit_price": 210.0, "total_price": 420.0},
            ],
            "created_at": now - timedelta(hours=2),
        }
    )
    target_db.customers.update_one({"id": c3["id"]}, {"$set": {"total_purchases": 680.0}})
    target_db.payments.insert_one(
        {
            "id": next_id("payments", target_db),
            "transaction_code": f"PAY-{now.strftime('%Y%m%d')}-0002",
            "payment_direction": "incoming",
            "payment_type": "sale_payment",
            "sale_id": s3_id,
            "invoice_number": s3_inv,
            "purchase_id": None,
            "purchase_number": "",
            "customer_id": c3["id"],
            "supplier_id": None,
            "party_name": c3["name"],
            "amount": 680.0,
            "tendered_amount": 680.0,
            "change_amount": 0.0,
            "payment_method": "debit_card",
            "reference_number": "POS-774129",
            "payment_date": now - timedelta(hours=2),
            "notes": f"Debit card payment for {s3_inv}",
            "recorded_by": "Sunita Devi",
        }
    )

    # Today Sale 4 (Cash Walk-in)
    s4_id = next_id("sales", target_db)
    s4_inv = f"INV-{now.strftime('%Y%m%d')}-0002"
    target_db.sales.insert_one(
        {
            "id": s4_id,
            "invoice_number": s4_inv,
            "customer_id": None,
            "customer_name": "Walk-in Customer",
            "customer_phone": "",
            "sale_date": now - timedelta(hours=1),
            "subtotal": 324.0,
            "discount_amount": 0.0,
            "tax_percent": 0.0,
            "tax_amount": 0.0,
            "total_amount": 324.0,
            "amount_paid": 324.0,
            "balance_due": 0.0,
            "change_returned": 176.0,
            "payment_method": "cash",
            "payment_status": "paid",
            "notes": "",
            "cashier_name": "Sunita Devi",
            "items": [
                {"product_id": products["PRD-008"]["id"], "product_code": "PRD-008", "product_name": products["PRD-008"]["name"], "unit": "packet", "quantity": 2.0, "unit_price": 60.0, "total_price": 120.0},
                {"product_id": products["PRD-011"]["id"], "product_code": "PRD-011", "product_name": products["PRD-011"]["name"], "unit": "packet", "quantity": 3.0, "unit_price": 40.0, "total_price": 120.0},
                {"product_id": products["PRD-017"]["id"], "product_code": "PRD-017", "product_name": products["PRD-017"]["name"], "unit": "piece", "quantity": 2.0, "unit_price": 42.0, "total_price": 84.0},
            ],
            "created_at": now - timedelta(hours=1),
        }
    )
    target_db.payments.insert_one(
        {
            "id": next_id("payments", target_db),
            "transaction_code": f"PAY-{now.strftime('%Y%m%d')}-0003",
            "payment_direction": "incoming",
            "payment_type": "sale_payment",
            "sale_id": s4_id,
            "invoice_number": s4_inv,
            "purchase_id": None,
            "purchase_number": "",
            "customer_id": None,
            "supplier_id": None,
            "party_name": "Walk-in Customer",
            "amount": 324.0,
            "tendered_amount": 500.0,
            "change_amount": 176.0,
            "payment_method": "cash",
            "reference_number": "",
            "payment_date": now - timedelta(hours=1),
            "notes": f"Cash payment for {s4_inv}",
            "recorded_by": "Sunita Devi",
        }
    )

    # Today Sale 5 (Unpaid Credit Sale to Suresh Babu)
    c2 = customers["CUST-002"]
    s5_id = next_id("sales", target_db)
    s5_inv = f"INV-{now.strftime('%Y%m%d')}-0003"
    target_db.sales.insert_one(
        {
            "id": s5_id,
            "invoice_number": s5_inv,
            "customer_id": c2["id"],
            "customer_name": c2["name"],
            "customer_phone": c2["phone"],
            "sale_date": now - timedelta(minutes=30),
            "subtotal": 851.0,
            "discount_amount": 0.0,
            "tax_percent": 0.0,
            "tax_amount": 0.0,
            "total_amount": 851.0,
            "amount_paid": 0.0,
            "balance_due": 851.0,
            "change_returned": 0.0,
            "payment_method": "credit",
            "payment_status": "unpaid",
            "notes": "Payable at month end",
            "cashier_name": "Ramesh Kumar",
            "items": [
                {"product_id": products["PRD-001"]["id"], "product_code": "PRD-001", "product_name": products["PRD-001"]["name"], "unit": "kg", "quantity": 5.0, "unit_price": 115.0, "total_price": 575.0},
                {"product_id": products["PRD-021"]["id"], "product_code": "PRD-021", "product_name": products["PRD-021"]["name"], "unit": "packet", "quantity": 1.0, "unit_price": 138.0, "total_price": 138.0},
                {"product_id": products["PRD-022"]["id"], "product_code": "PRD-022", "product_name": products["PRD-022"]["name"], "unit": "bottle", "quantity": 1.0, "unit_price": 110.0, "total_price": 110.0},
                {"product_id": products["PRD-023"]["id"], "product_code": "PRD-023", "product_name": products["PRD-023"]["name"], "unit": "packet", "quantity": 1.0, "unit_price": 28.0, "total_price": 28.0},
            ],
            "created_at": now - timedelta(minutes=30),
        }
    )
    target_db.customers.update_one(
        {"id": c2["id"]},
        {"$set": {"total_purchases": 851.0, "credit_balance": 851.0}},
    )
    return True


def _seed_users(target_db, created_at):
    users = [
        ("owner", "Ramesh Kumar", "Owner", "owner123"),
        ("cashier", "Sunita Devi", "Cashier", "cashier123"),
        ("staff", "Mahesh Patel", "Staff", "staff123"),
    ]
    for username, full_name, role, raw_pw in users:
        target_db.users.insert_one(
            {
                "id": next_id("users", target_db),
                "username": username,
                "full_name": full_name,
                "role": role,
                "password_hash": hash_password(raw_pw),
                "is_active": True,
                "created_at": created_at,
                "last_login": None,
            }
        )
