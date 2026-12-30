# Cloud Kitchen Order Management System

A cloud kitchen order management system with a Django REST Framework backend and a React (Vite) frontend.

## Features

- User registration, JWT login, and role-based access (`OWNER`, `MANAGER`, `KITCHEN_STAFF`, `DELIVERY_PARTNER`, `CUSTOMER`)
- Menu categories, items, combos, and automatic stock-based availability
- Recipe-based ingredient inventory with batch tracking, FEFO deduction, wastage logging, and low-stock alerts
- Order lifecycle with strict state transitions, billing engine, coupons, and automatic offers
- Payments (COD, UPI, CARD) with idempotent callbacks, timeout expiry, and refunds
- Priority-based kitchen queue and least-loaded delivery partner assignment
- Supplier purchase orders, operational notifications (console and WhatsApp links), audit logs, and sales reports
- Lean React web UI for customers and staff roles

## Project Layout

- `backend/` — Django 5 + Django REST Framework API
- `frontend/` — React 18 + Vite web app

## Backend Setup

```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env` if you want to customize settings, and export the environment variables (or set them in your shell). SQLite is used by default when `DB_NAME` is not set.

```bash
python manage.py migrate
python manage.py runserver
```

- Health check: `http://127.0.0.1:8000/api/health`
- API documentation (Swagger UI): `http://127.0.0.1:8000/api/docs/`

## Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. The Vite dev server proxies `/api` requests to `http://127.0.0.1:8000`.

## Running Checks

Backend (in `backend/`):

```bash
ruff format --check .
ruff check .
pytest
```

Frontend (in `frontend/`):

```bash
npm run format:check
npm run lint
npm test
npm run build
```

## Seeding Demo Data

Set `DEMO_PASSWORD` in your environment and run:

```bash
cd backend
python manage.py seed_demo_data
```

Demo accounts created by the seed command (all use the `DEMO_PASSWORD` you provided):

| Role | Email |
|---|---|
| Owner | `owner@kitchen.test` |
| Manager | `manager@kitchen.test` |
| Kitchen Staff | `kitchen@kitchen.test` |
| Delivery Partner | `partner@kitchen.test` |
| Customer | `customer@kitchen.test` |

Sample coupons: `WELCOME20` (20% off, min ₹200) and `FIRST50` (flat ₹50 off, min ₹200).
