from flask import Blueprint, g, jsonify, request, session
from app.auth import (
    create_auth_token,
    get_current_user,
    hash_password,
    login_required,
    serialize_user,
    verify_password,
)
from app.db import get_db
from app.utils.dates import now_local

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.get("/me")
def get_me():
    user = get_current_user()
    if not user:
        session.pop("user_id", None)
        return jsonify({"authenticated": False, "error": "Not logged in."}), 401
    return jsonify({"authenticated": True, "user": serialize_user(user)})


@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip().lower()
    password = data.get("password") or ""

    if not username or not password:
        return jsonify({"error": "Please enter both username and password."}), 400

    db = get_db()
    user = db.users.find_one({"username": username})
    if not user or not verify_password(password, user.get("password_hash", "")):
        return jsonify({"error": "Invalid username or password."}), 401

    if not user.get("is_active", True):
        return jsonify({"error": "This staff account is deactivated. Please contact the Owner."}), 403

    now = now_local()
    db.users.update_one({"id": user["id"]}, {"$set": {"last_login": now}})
    user["last_login"] = now

    session.clear()
    session.permanent = True
    session["user_id"] = user["id"]

    token = create_auth_token(user["id"])

    return jsonify(
        {
            "authenticated": True,
            "token": token,
            "user": serialize_user(user),
            "message": f"Welcome, {user['full_name']}!",
        }
    )


@auth_bp.post("/logout")
def logout():
    session.clear()
    return jsonify({"message": "Logged out successfully."})


@auth_bp.post("/change-password")
@login_required
def change_password():
    data = request.get_json(silent=True) or {}
    current_password = data.get("current_password") or ""
    new_password = data.get("new_password") or ""

    if not current_password or not new_password:
        return jsonify({"error": "Current password and new password are required."}), 400
    if len(new_password) < 6:
        return jsonify({"error": "New password must be at least 6 characters long."}), 400

    db = get_db()
    user = db.users.find_one({"id": g.current_user["id"]})
    if not user or not verify_password(current_password, user.get("password_hash", "")):
        return jsonify({"error": "Current password is incorrect."}), 400

    db.users.update_one(
        {"id": user["id"]},
        {"$set": {"password_hash": hash_password(new_password)}},
    )
    return jsonify({"message": "Password changed successfully."})
