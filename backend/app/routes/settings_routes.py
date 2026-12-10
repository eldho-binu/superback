import io
import json
from datetime import datetime
from flask import Blueprint, g, jsonify, request, send_file
from pymongo import ASCENDING
from app.auth import hash_password, login_required, roles_required, serialize_user
from app.db import clean_doc, ensure_indexes, get_db, next_id
from app.utils.dates import now_local

settings_bp = Blueprint("settings", __name__, url_prefix="/api")

DEFAULT_SETTINGS = {
    "supermarket_name": "Annapurna Fresh Mart",
    "supermarket_address": "14 MG Road, Indiranagar, Bengaluru - 560038",
    "supermarket_phone": "+91 98450 12345",
    "supermarket_gst": "29ABCDE1234F1Z5",
    "currency_symbol": "₹",
    "tax_enabled": "false",
    "default_tax_percent": "0",
    "receipt_footer": "Thank you for shopping with us! Visit again.",
}

BACKUP_COLLECTIONS = [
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
]


def ensure_default_settings(db=None):
    target_db = db if db is not None else get_db()
    now = now_local()
    for key, val in DEFAULT_SETTINGS.items():
        if not target_db.settings.find_one({"key": key}):
            target_db.settings.insert_one({"key": key, "value": val, "updated_at": now})


def _get_settings_dict(db) -> dict:
    ensure_default_settings(db)
    return {row["key"]: row["value"] for row in db.settings.find()}


@settings_bp.get("/settings")
@login_required
def get_settings():
    db = get_db()
    settings_data = _get_settings_dict(db)
    settings_data["active_user"] = serialize_user(g.current_user)
    users = []
    if g.current_user.get("role") == "Owner":
        users = [serialize_user(u) for u in db.users.find(sort=[("id", ASCENDING)])]
    return jsonify({"settings": settings_data, "users": users})


@settings_bp.put("/settings")
@roles_required("Owner")
def update_settings():
    db = get_db()
    data = request.get_json(silent=True) or {}
    allowed_keys = set(DEFAULT_SETTINGS.keys())

    if "default_tax_percent" in data:
        try:
            tax_val = float(data["default_tax_percent"])
            if tax_val < 0 or tax_val > 100:
                return jsonify({"error": "Default tax percentage must be between 0 and 100."}), 400
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid default tax percentage."}), 400

    now = now_local()
    for key, val in data.items():
        if key not in allowed_keys:
            continue
        str_val = str(val).lower() if isinstance(val, bool) else str(val or "").strip()
        db.settings.update_one(
            {"key": key},
            {"$set": {"key": key, "value": str_val, "updated_at": now}},
            upsert=True,
        )

    settings_data = _get_settings_dict(db)
    settings_data["active_user"] = serialize_user(g.current_user)
    return jsonify({"settings": settings_data, "message": "Settings saved successfully."})


@settings_bp.get("/users")
@roles_required("Owner")
def list_users():
    db = get_db()
    users = [serialize_user(u) for u in db.users.find(sort=[("id", ASCENDING)])]
    return jsonify({"users": users})


@settings_bp.post("/users")
@roles_required("Owner")
def create_user():
    db = get_db()
    data = request.get_json(silent=True) or {}
    full_name = (data.get("full_name") or "").strip()
    username = (data.get("username") or "").strip().lower()
    password = data.get("password") or ""
    role = (data.get("role") or "Cashier").strip()

    if not full_name or not username:
        return jsonify({"error": "Full name and username are required."}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters long."}), 400
    if role not in ("Owner", "Cashier", "Staff"):
        return jsonify({"error": "Role must be Owner, Cashier, or Staff."}), 400
    if db.users.find_one({"username": username}):
        return jsonify({"error": f"Username '{username}' already exists."}), 400

    user = {
        "id": next_id("users", db),
        "username": username,
        "full_name": full_name,
        "role": role,
        "password_hash": hash_password(password),
        "is_active": True,
        "created_at": now_local(),
        "last_login": None,
    }
    db.users.insert_one(user)
    return jsonify({"user": serialize_user(user), "message": f"Staff user '{user['full_name']}' created."}), 201


@settings_bp.put("/users/<int:user_id>")
@roles_required("Owner")
def update_user(user_id):
    db = get_db()
    user = db.users.find_one({"id": user_id})
    if not user:
        return jsonify({"error": "Staff user not found."}), 404

    data = request.get_json(silent=True) or {}
    updates = {}

    if "full_name" in data:
        full_name = (data.get("full_name") or "").strip()
        if not full_name:
            return jsonify({"error": "Full name cannot be empty."}), 400
        updates["full_name"] = full_name

    if "role" in data:
        role = (data.get("role") or "").strip()
        if role not in ("Owner", "Cashier", "Staff"):
            return jsonify({"error": "Role must be Owner, Cashier, or Staff."}), 400
        if user_id == g.current_user["id"] and role != "Owner":
            return jsonify({"error": "You cannot remove your own Owner role."}), 400
        updates["role"] = role

    if "is_active" in data:
        is_active = bool(data["is_active"])
        if user_id == g.current_user["id"] and not is_active:
            return jsonify({"error": "You cannot deactivate your own active account."}), 400
        updates["is_active"] = is_active

    if updates:
        db.users.update_one({"id": user_id}, {"$set": updates})
    updated = db.users.find_one({"id": user_id})
    return jsonify({"user": serialize_user(updated), "message": f"Updated user '{updated['full_name']}'."})


@settings_bp.post("/users/<int:user_id>/reset-password")
@roles_required("Owner")
def reset_user_password(user_id):
    db = get_db()
    user = db.users.find_one({"id": user_id})
    if not user:
        return jsonify({"error": "Staff user not found."}), 404

    data = request.get_json(silent=True) or {}
    new_password = data.get("new_password") or ""
    if len(new_password) < 6:
        return jsonify({"error": "New password must be at least 6 characters long."}), 400

    db.users.update_one({"id": user_id}, {"$set": {"password_hash": hash_password(new_password)}})
    return jsonify({"message": f"Password reset for {user['full_name']}."})


def _serialize_json_value(val):
    if isinstance(val, datetime):
        return {"__dt__": val.isoformat()}
    if isinstance(val, list):
        return [_serialize_json_value(v) for v in val]
    if isinstance(val, dict):
        return {k: _serialize_json_value(v) for k, v in val.items() if k != "_id"}
    return val


def _deserialize_json_value(val):
    if isinstance(val, list):
        return [_deserialize_json_value(v) for v in val]
    if isinstance(val, dict):
        if "__dt__" in val and len(val) == 1:
            return datetime.fromisoformat(val["__dt__"])
        return {k: _deserialize_json_value(v) for k, v in val.items()}
    return val


@settings_bp.get("/backup")
@roles_required("Owner")
def download_backup():
    db = get_db()
    dump = {
        "backup_version": 1,
        "database_type": "mongodb",
        "exported_at": now_local().isoformat(),
        "collections": {},
    }
    for col_name in BACKUP_COLLECTIONS:
        docs = [clean_doc(d) for d in db[col_name].find()]
        dump["collections"][col_name] = _serialize_json_value(docs)

    buf = io.BytesIO(json.dumps(dump, indent=2, ensure_ascii=False).encode("utf-8"))
    filename = f"supermarket_mongo_backup_{now_local().strftime('%Y%m%d_%H%M%S')}.json"
    return send_file(buf, as_attachment=True, download_name=filename, mimetype="application/json")


@settings_bp.post("/restore")
@roles_required("Owner")
def restore_backup():
    if "file" not in request.files:
        return jsonify({"error": "Please select a backup .json file to restore."}), 400

    uploaded = request.files["file"]
    if not uploaded.filename or not uploaded.filename.lower().endswith(".json"):
        return jsonify({"error": "Please upload a valid .json MongoDB backup file."}), 400

    try:
        payload = json.loads(uploaded.read().decode("utf-8"))
    except Exception:
        return jsonify({"error": "Invalid JSON backup file."}), 400

    collections = payload.get("collections")
    required = {"products", "customers", "sales", "purchases", "users"}
    if not isinstance(collections, dict) or not required.issubset(collections.keys()):
        return jsonify({"error": "The uploaded file is not a valid supermarket MongoDB backup."}), 400

    db = get_db()
    for col_name in BACKUP_COLLECTIONS:
        if col_name not in collections:
            continue
        docs = _deserialize_json_value(collections[col_name])
        db[col_name].delete_many({})
        if docs:
            db[col_name].insert_many(docs)

    ensure_indexes(db)
    return jsonify({"message": "MongoDB database restored successfully."})
