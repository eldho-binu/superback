from pathlib import Path
from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS
from config import Config
from app.db import init_db
from app.routes import register_blueprints


def create_app(test_config=None, seed_on_start=True, mongo_db=None):
    project_root = Path(__file__).resolve().parent.parent.parent
    frontend_dir = project_root / "frontend"

    app = Flask(__name__, static_folder=str(frontend_dir), static_url_path="")
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    CORS(app, supports_credentials=True)
    init_db(app, mongo_db=mongo_db)
    register_blueprints(app)

    @app.get("/api/health")
    def health_check():
        return jsonify(
            {
                "status": "ok",
                "database": "mongodb",
                "service": "Supermarket Billing & Inventory API",
            }
        )

    @app.get("/")
    def serve_index():
        return send_from_directory(str(frontend_dir), "index.html")

    @app.errorhandler(404)
    def handle_404(err):
        return jsonify({"error": "Resource not found."}), 404

    if seed_on_start:
        with app.app_context():
            from app.utils.seed import seed_sample_data

            seed_sample_data(force=False)

    return app
