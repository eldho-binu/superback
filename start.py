import os
import sys
import threading
import webbrowser
from pathlib import Path
from dotenv import load_dotenv
from pymongo.errors import PyMongoError

ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

load_dotenv(ROOT_DIR / ".env")

from app import create_app  # noqa: E402
from app.db import ensure_db_ready  # noqa: E402


def main():
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "5000"))

    try:
        app = create_app()
        with app.app_context():
            ensure_db_ready(seed_on_start=True)
    except PyMongoError as exc:
        print("=" * 65)
        print("  ERROR: Could not connect to MongoDB!")
        print(f"  MONGO_URI: {os.environ.get('MONGO_URI', 'mongodb://127.0.0.1:27017/')}")
        print(f"  Details: {exc}")
        print("")
        print("  Please make sure MongoDB Community Server is running locally,")
        print("  OR set MONGO_URI and MONGO_DB_NAME in your .env file.")
        print("  See README.md for step-by-step MongoDB setup instructions.")
        print("=" * 65)
        sys.exit(1)

    url = f"http://{host}:{port}"
    print("=" * 65)
    print("  Supermarket Billing & Inventory Management System (MongoDB)")
    print(f"  Running locally at: {url}")
    print("  Default Logins: owner/owner123 | cashier/cashier123 | staff/staff123")
    print("  Press Ctrl+C to stop the server.")
    print("=" * 65)

    if os.environ.get("NO_BROWSER", "").lower() not in ("1", "true"):
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()

    app.run(host=host, port=port, debug=False)


if __name__ == "__main__":
    main()
