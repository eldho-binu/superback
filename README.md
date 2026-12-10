# Supermarket Billing and Inventory Management System

A practical, easy-to-use Supermarket Billing and Inventory Management System built with **Python (Flask + PyMongo + bcrypt)**, **MongoDB**, and **HTML5 / CSS3 / Vanilla JavaScript + Chart.js**.

Designed specifically for small supermarkets and store staff aged 30+, featuring large readable text (`16px+`), clear labels, simple workflows, role-based login, and a calm light theme (`#FFF4F6` blush background, `#16B8A6` teal accents, `#FFFFFF` cards).

---

## Key Features

1. **Secure Login & Role-Based Access (`Owner`, `Cashier`, `Staff`)**:
   - Session-based authentication with `bcrypt` password hashing and change-password support.
   - **Owner**: Full access to all 10 modules, user account management, store settings, product deletion, reports, and MongoDB backup/restore.
   - **Cashier**: Dashboard, Billing / New Sale, Customers, Credit Management, Products (view), Inventory (view), Transaction History (view & print invoices).
   - **Staff**: Dashboard, Products (add/edit), Purchases & Suppliers, Inventory / Stock (view & adjust).
2. **Dashboard**: Live summary cards (Today's Sales, Today's Bills, Today's Cash Collection, Total Products, Low-Stock Alerts, Total Customer Credit), recent sales, low-stock notifications, recent purchases, and quick action buttons.
3. **Product Management**: Add, edit, and delete/archive products with Product ID, optional Barcode, Category, Supplier, Purchase/Selling prices, Available Stock, Minimum Stock Level, and Unit (`kg`, `litre`, `piece`, `packet`, `bottle`, etc.).
4. **Billing / New Sale**: Fast product search by name, Product ID, or barcode; decimal & integer quantities; automatic subtotal, optional discount, optional tax; Walk-in or registered customer selection; duplicate submission protection; and print-friendly Tax Invoice / Cash Memo.
5. **Cash, Debit Card, Credit & Split Payments**: Cash received & change calculation, debit card reference tracking (no sensitive card data stored), customer credit sales, and split Cash + Debit Card payments.
6. **Customer Management**: Customer directory with total purchases, outstanding credit balance, purchase history, and payment history.
7. **Customer Credit Management**: Track customers with outstanding credit, accept full or partial payments (or explicit advance payments), and automatically update invoice balances.
8. **Purchases & Suppliers**: Manage suppliers, create multi-item purchase orders, mark goods received to automatically increase stock, and record full or partial supplier payments.
9. **Inventory & Low-Stock Alerts**: Live stock levels (`In Stock`, `Low Stock`, `Out of Stock`), one-click restock purchase orders, authorized stock adjustments with mandatory reason, and full Stock Movement History.
10. **Sales Reports, History & Settings**: Today, Yesterday, Last 7 Days, This Month, and Custom Date Range reports with Chart.js visualizations and CSV export; searchable Transaction History; and MongoDB JSON Backup & Restore.

---

## Project Structure

```text
supermarketapp/
├── backend/
│   ├── app/
│   │   ├── auth.py          # bcrypt password hashing, session & role guards
│   │   ├── db.py            # PyMongo connection, indexes, atomic counters
│   │   ├── routes/          # Flask REST API Blueprints (/api/*)
│   │   ├── services/        # Atomic billing, credit, purchase & stock logic
│   │   └── utils/           # Decimal money helpers, serializers, seed data
│   ├── config.py
│   ├── run.py
│   └── requirements.txt
├── frontend/
│   ├── index.html           # Login screen + App shell, sidebar & topbar
│   ├── pages/               # 10 separate HTML views
│   ├── css/                 # style.css, components.css, responsive.css
│   ├── js/                  # api.js, app.js, and 10 page controllers
│   └── assets/              # Local Chart.js bundle (works offline)
├── tests/
│   └── test_supermarket.py  # Automated pytest suite (MongoDB + Auth)
├── .env.example
├── README.md
└── start.py                 # One-command launcher
```

---

## Installation & MongoDB Setup (Windows)

### 1. Prerequisites
- Python **3.10 or newer** installed on Windows.
- **MongoDB**: either:
  - **Local MongoDB Community Server** running on `mongodb://127.0.0.1:27017/`, **OR**
  - A **MongoDB Atlas** cloud connection string (`mongodb+srv://...`).

### 2. Install Python Dependencies
Open Command Prompt or PowerShell in the `supermarketapp` folder and run:

```powershell
pip install -r backend\requirements.txt
```

### 3. Configure `.env`
Copy `.env.example` to `.env`:

```powershell
copy .env.example .env
```

Edit `.env` if you are using MongoDB Atlas or a custom MongoDB URI:

```env
FLASK_ENV=development
SECRET_KEY=replace-with-a-long-random-secret-key
MONGO_URI=mongodb://127.0.0.1:27017/
MONGO_DB_NAME=supermarket_db
PORT=5000
HOST=127.0.0.1
```

### 4. Automatic Database Seeding
When the application connects to MongoDB for the first time, it automatically creates all required indexes and seeds:
- **3 Default Staff Accounts**:
  - **Owner**: username `owner` / password `owner123`
  - **Cashier**: username `cashier` / password `cashier123`
  - **Staff**: username `staff` / password `staff123`
- **Sample Supermarket Data**: 24 Indian supermarket products across 6 categories, 6 customers, 4 suppliers, sample cash/card/credit sales, sample purchases, and low-stock / zero-stock alerts.

> **Important:** After logging in as `owner`, please change the default passwords via **Password** in the top bar or **Settings -> Staff Login Accounts**.

### 5. Run the Application
From the `supermarketapp` root folder:

```powershell
python start.py
```

This starts the local server at **http://127.0.0.1:5000** and opens it in your browser automatically.

---

## Running Automated Tests

The test suite uses `mongomock` so it runs cleanly without needing a live `mongod` service:

```powershell
pytest -v tests/test_supermarket.py
```

---

## MongoDB Backup & Restore

- **Backup**: Log in as `Owner` and go to **Settings -> Download MongoDB Backup (.json)**.
- **Restore**: Go to **Settings -> Restore from Backup File (.json)** and select a saved `.json` backup file.

---

## Deploying Backend & Frontend Separately on Vercel

This repository is structured as a monorepo with independent Vercel configurations (`backend/index.py` for Vercel's native Flask runtime and `frontend/vercel.json` for static hosting).

### Step 1: Deploy Backend on Vercel
1. In Vercel, click **Add New -> Project** and import your GitHub repository (`eldho-binu/superback`).
2. Set **Root Directory** to `backend`.
3. Add the following **Environment Variables** in Vercel:
   - `MONGO_URI` — your MongoDB Atlas connection string (e.g. `mongodb+srv://user:pass@cluster.mongodb.net/?retryWrites=true&w=majority`)
   - `MONGO_DB_NAME` — `supermarket_db`
   - `SECRET_KEY` — a long random secret string
   - `CORS_ORIGINS` — `*` (or your frontend Vercel URL, e.g. `https://your-frontend.vercel.app`)
4. Deploy and copy your backend URL (e.g. `https://superback-api.vercel.app`).

### Step 2: Point Frontend to Backend & Deploy Frontend on Vercel
1. Open `frontend/js/config.js` and set `API_BASE_URL` to your deployed backend URL (without a trailing slash):
   ```js
   window.APP_CONFIG = {
     API_BASE_URL: "https://superback-api.vercel.app",
   };
   ```
2. Commit and push the update to GitHub.
3. In Vercel, click **Add New -> Project**, import the same GitHub repository, and set **Root Directory** to `frontend`.
4. Leave **Framework Preset** as `Other` (static site) and click **Deploy**.
5. *(Optional)* Once deployed, update `CORS_ORIGINS` on your Backend Vercel project to your exact Frontend URL for stricter origin locking.
