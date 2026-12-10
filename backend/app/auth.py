from functools import wraps
import bcrypt
from flask import g, jsonify, session
from app.db import clean_doc, get_db
from app.utils.dates import format_dt

ROLE_PAGES = {
    "Owner": [
        "dashboard",
        "products",
        "billing",
        "customers",
        "credit",
        "purchases",
        "inventory",
        "reports",
        "history",
        "settings",
    ],
    "Cashier": [
        "dashboard",
        "billing",
        "customers",
        "credit",
        "products",
        "inventory",
        "history",
    ],
    "Staff": [
        "dashboard",
        "products",
        "purchases",
        "inventory",
    ],
}


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against its stored bcrypt hash."""
    if not plain_password or not password_hash:
        return False
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def serialize_user(user_doc: dict) -> dict:
    """Return a safe public representation of a user without password_hash."""
    role = user_doc.get("role", "Cashier")
    return {
        "id": user_doc["id"],
        "username": user_doc["username"],
        "full_name": user_doc["full_name"],
        "role": role,
        "is_active": bool(user_doc.get("is_active", True)),
        "allowed_pages": ROLE_PAGES.get(role, ["dashboard"]),
        "created_at": format_dt(user_doc.get("created_at")),
        "last_login": format_dt(user_doc.get("last_login")),
    }


def get_current_user():
    """Load the currently authenticated user from Flask session."""
    user_id = session.get("user_id")
    if not user_id:
        return None
    db = get_db()
    user = db.users.find_one({"id": int(user_id), "is_active": True})
    return clean_doc(user)


def login_required(fn):
    """Require an active authenticated user session."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if not user:
            session.pop("user_id", None)
            return jsonify({"error": "Authentication required. Please log in."}), 401
        g.current_user = user
        return fn(*args, **kwargs)
    return wrapper


def roles_required(*roles):
    """Require the authenticated user to hold one of the specified roles."""
    def decorator(fn):
        @wraps(fn)
        @login_required
        def wrapper(*args, **kwargs):
            if g.current_user.get("role") not in roles:
                return jsonify(
                    {
                        "error": f"Access denied. This action requires {', '.join(roles)} permission."
                    }
                ), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator
