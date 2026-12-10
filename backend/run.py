import os
import sys
from pathlib import Path
from dotenv import load_dotenv
from pymongo.errors import PyMongoError

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

load_dotenv(BACKEND_DIR.parent / ".env")

from app import create_app  # noqa: E402
from app.db import ensure_db_ready  # noqa: E402

try:
    app = create_app()
    with app.app_context():
        ensure_db_ready(seed_on_start=True)
except PyMongoError as exc:
    print(f"ERROR: Could not connect to MongoDB ({exc}). Check MONGO_URI in .env.")
    sys.exit(1)

if __name__ == "__main__":
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "5000"))
    print(f"Starting Supermarket Billing & Inventory System at http://{host}:{port}")
    app.run(host=host, port=port, debug=False)
