from pathlib import Path
from urllib.parse import urlparse
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from pymongo.errors import PyMongoError
from config import Config
from app.db import ensure_db_ready, init_db
from app.routes import register_blueprints


def create_app(test_config=None, seed_on_start=True, mongo_db=None):
    project_root = Path(__file__).resolve().parent.parent.parent
    frontend_dir = project_root / "frontend"
    has_frontend = (frontend_dir / "index.html").exists()

    if has_frontend:
        app = Flask(__name__, static_folder=str(frontend_dir), static_url_path="")
    else:
        app = Flask(__name__)

    app.config.from_object(Config)
    app.config["SEED_ON_START"] = seed_on_start
    if test_config:
        app.config.update(test_config)

    def _normalize_origin(val: str) -> str:
        val = val.strip().rstrip("/")
        if "://" in val:
            parsed = urlparse(val)
            if parsed.scheme and parsed.netloc:
                return f"{parsed.scheme}://{parsed.netloc}"
        return val

    cors_raw = str(app.config.get("CORS_ORIGINS", "*")).strip() or "*"
    origins_list = [_normalize_origin(o) for o in cors_raw.split(",") if o.strip()]
    if "*" in origins_list:
        CORS(
            app,
            resources={r"/*": {"origins": "*"}},
            allow_headers=["Content-Type", "Authorization"],
            methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        )
    else:
        CORS(
            app,
            resources={r"/*": {"origins": origins_list}},
            supports_credentials=True,
            allow_headers=["Content-Type", "Authorization"],
            methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        )

    @app.after_request
    def _ensure_cors_headers(response):
        origin = _normalize_origin(request.headers.get("Origin") or "")
        if "*" in origins_list:
            response.headers.setdefault("Access-Control-Allow-Origin", "*")
            response.headers.setdefault("Access-Control-Allow-Headers", "Content-Type, Authorization")
            response.headers.setdefault("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        elif origin and origin in origins_list:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Credentials"] = "true"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
            response.headers["Vary"] = "Origin"
        return response

    init_db(app, mongo_db=mongo_db)
    register_blueprints(app)

    @app.before_request
    def _ensure_mongo_for_api():
        if request.method == "OPTIONS":
            return None
        if not request.path.startswith("/api/") or request.path == "/api/health":
            return None
        try:
            ensure_db_ready(seed_on_start=seed_on_start)
        except PyMongoError as exc:
            return jsonify(
                {
                    "error": f"Database connection failed. Check MONGO_URI in server environment variables. ({exc})"
                }
            ), 503
        except Exception as exc:
            return jsonify({"error": f"Server initialization error: {exc}"}), 500
        return None

    @app.get("/api/health")
    def health_check():
        try:
            ensure_db_ready(seed_on_start=seed_on_start)
            return jsonify(
                {
                    "status": "ok",
                    "database": "mongodb",
                    "db_connected": True,
                    "service": "Supermarket Billing & Inventory API",
                }
            )
        except Exception as exc:
            return jsonify(
                {
                    "status": "error",
                    "database": "mongodb",
                    "db_connected": False,
                    "error": str(exc),
                }
            ), 503

    @app.get("/")
    def serve_index():
        if has_frontend:
            return send_from_directory(str(frontend_dir), "index.html")
        return jsonify(
            {
                "status": "ok",
                "database": "mongodb",
                "service": "Supermarket Billing & Inventory Backend API",
                "health": "/api/health",
            }
        )

    @app.errorhandler(404)
    def handle_404(err):
        return jsonify({"error": "Resource not found."}), 404

    if mongo_db is not None and seed_on_start:
        with app.app_context():
            from app.utils.seed import seed_sample_data

            seed_sample_data(force=False)

    return app
