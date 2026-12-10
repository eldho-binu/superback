import certifi
from flask import current_app
from pymongo import ASCENDING, DESCENDING, MongoClient, ReturnDocument

COLLECTION_COUNTERS = "counters"


def init_db(app, mongo_db=None):
    """Store MongoDB configuration or injected test database on the Flask app."""
    if mongo_db is not None:
        app.extensions["mongo_client"] = None
        app.extensions["mongo_db"] = mongo_db
        app.extensions["mongo_initialized"] = True
        ensure_indexes(mongo_db)
    else:
        app.extensions["mongo_client"] = None
        app.extensions["mongo_db"] = None
        app.extensions["mongo_initialized"] = False


def ensure_db_ready(seed_on_start: bool = True):
    """Lazily connect to MongoDB, create indexes, and seed initial data once."""
    if current_app.extensions.get("mongo_initialized") and current_app.extensions.get("mongo_db") is not None:
        return current_app.extensions["mongo_db"]

    uri = str(current_app.config["MONGO_URI"]).strip().strip('"').strip("'")
    db_name = str(current_app.config.get("MONGO_DB_NAME", "supermarket_db")).strip().strip('"').strip("'")
    client_kwargs = {"serverSelectionTimeoutMS": 5000}
    if uri.startswith("mongodb+srv://") or "tls=true" in uri.lower() or "ssl=true" in uri.lower():
        client_kwargs["tlsCAFile"] = certifi.where()
    client = MongoClient(uri, **client_kwargs)
    client.admin.command("ping")
    db = client[db_name]

    ensure_indexes(db)
    current_app.extensions["mongo_client"] = client
    current_app.extensions["mongo_db"] = db
    current_app.extensions["mongo_initialized"] = True

    if seed_on_start:
        from app.utils.seed import seed_sample_data

        seed_sample_data(force=False, db=db)

    return db


def get_db():
    """Return active MongoDB database instance, connecting lazily if needed."""
    db = current_app.extensions.get("mongo_db")
    if db is not None:
        return db
    return ensure_db_ready(seed_on_start=current_app.config.get("SEED_ON_START", True))


def ensure_indexes(db):
    """Create indexes for fast queries and uniqueness guarantees."""
    db.categories.create_index([("id", ASCENDING)], unique=True)
    db.categories.create_index([("name", ASCENDING)], unique=True)

    db.suppliers.create_index([("id", ASCENDING)], unique=True)
    db.suppliers.create_index([("name", ASCENDING)])

    db.products.create_index([("id", ASCENDING)], unique=True)
    db.products.create_index([("product_code", ASCENDING)], unique=True)
    db.products.create_index([("barcode", ASCENDING)], unique=True, sparse=True)
    db.products.create_index([("name", ASCENDING)])
    db.products.create_index([("category_id", ASCENDING)])

    db.customers.create_index([("id", ASCENDING)], unique=True)
    db.customers.create_index([("customer_code", ASCENDING)], unique=True)
    db.customers.create_index([("name", ASCENDING)])
    db.customers.create_index([("phone", ASCENDING)])

    db.sales.create_index([("id", ASCENDING)], unique=True)
    db.sales.create_index([("invoice_number", ASCENDING)], unique=True)
    db.sales.create_index([("client_request_id", ASCENDING)], unique=True, sparse=True)
    db.sales.create_index([("sale_date", DESCENDING)])
    db.sales.create_index([("customer_id", ASCENDING)])

    db.payments.create_index([("id", ASCENDING)], unique=True)
    db.payments.create_index([("transaction_code", ASCENDING)], unique=True)
    db.payments.create_index([("payment_date", DESCENDING)])
    db.payments.create_index([("customer_id", ASCENDING)])

    db.purchases.create_index([("id", ASCENDING)], unique=True)
    db.purchases.create_index([("purchase_number", ASCENDING)], unique=True)
    db.purchases.create_index([("purchase_date", DESCENDING)])
    db.purchases.create_index([("supplier_id", ASCENDING)])

    db.stock_movements.create_index([("id", ASCENDING)], unique=True)
    db.stock_movements.create_index([("product_id", ASCENDING), ("created_at", DESCENDING)])

    db.users.create_index([("id", ASCENDING)], unique=True)
    db.users.create_index([("username", ASCENDING)], unique=True)

    db.settings.create_index([("key", ASCENDING)], unique=True)


def next_id(collection_name: str, db=None) -> int:
    """Atomically increment and return an integer ID sequence for a collection."""
    target_db = db if db is not None else get_db()
    counter = target_db[COLLECTION_COUNTERS].find_one_and_update(
        {"_id": collection_name},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return int(counter["seq"])


def compute_stock_status(stock_qty, min_stock_level) -> str:
    """Return consistent stock status label."""
    qty = float(stock_qty or 0)
    min_lvl = float(min_stock_level or 0)
    if qty <= 0:
        return "Out of Stock"
    if qty <= min_lvl:
        return "Low Stock"
    return "In Stock"


def clean_doc(doc: dict | None) -> dict | None:
    """Return a JSON-safe shallow copy without MongoDB's internal _id."""
    if not doc:
        return None
    out = dict(doc)
    out.pop("_id", None)
    return out
