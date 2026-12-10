import os
from datetime import timedelta


class Config:
    """Application configuration loaded from environment variables."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "supermarket-local-secret-key")
    MONGO_URI = os.environ.get("MONGO_URI", "mongodb://127.0.0.1:27017/")
    MONGO_DB_NAME = os.environ.get("MONGO_DB_NAME", "supermarket_db")
    CORS_ORIGINS = os.environ.get("CORS_ORIGINS", "*")
    JSON_SORT_KEYS = False

    IS_VERCEL = bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "None" if IS_VERCEL else "Lax"
    SESSION_COOKIE_SECURE = IS_VERCEL
    PERMANENT_SESSION_LIFETIME = timedelta(hours=12)
