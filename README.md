# ZAYORA. Fine Dining — Build by Harish

A full-stack **South Indian Fine Dining** restaurant web application built with **Django 5.2**, **Django REST Framework**, **Razorpay Checkout**, and **Gmail SMTP Notifications**, styled in a deep emerald-green & antique-gold editorial theme.

## Key Features
- **Luxury Emerald & Gold UI:** Matching ZAYORA. Fine Dining layout (`Home`, `About / Our Story`, `Menu`, `Order Tracker`, `Reservation`, `Contact`, and staff `Kitchen Portal`).
- **22 Authentic South Indian Dishes:** Starters & Bites, Dosas & Tiffin, Biryanis & Rice, Curries & Mains, Desserts, and Filter Coffee & Drinks.
- **Razorpay Payment Gateway:** Supports live UPI, Cards, NetBanking & Wallets with HMAC-SHA256 signature verification (`/order/<order_number>/pay/`). Automatically falls back to a safe **Test Simulator** when API keys are unset.
- **Branded Gmail Notifications:** Emerald-and-gold HTML emails sent automatically for:
  - Order confirmations (customer receipt + admin kitchen alert)
  - Kitchen order status updates
  - Table reservation confirmations
  - Guest contact inquiries
- **Hidden Staff Kitchen Portal (`/ops-kitchen/`):** Returns `404` to anonymous/non-staff users, hidden from navbar & `robots.txt` (override via `STAFF_PORTAL_PREFIX` env var). Features live order queue, daily revenue KPIs, reservation management, and sold-out / featured toggles.

## Local Setup

```powershell
python manage.py migrate
python manage.py seed_restaurant --reset
python manage.py runserver
```

Demo Credentials:
- **Staff / Kitchen Portal:** `chef_admin` / `Admin@1234` (visit `/ops-kitchen/` after signing in as staff)
- **Guest Customer:** `ananya` / `Guest@1234`
- **Promo Codes:** `ZAYORA10` · `WELCOME10` (10% off orders ≥ ₹500)

## Enable Live Razorpay & Gmail SMTP

Copy `.env.example` to your hosting environment variables:
- `RAZORPAY_KEY_ID` & `RAZORPAY_KEY_SECRET` (from Razorpay Dashboard → Settings → API Keys)
- `EMAIL_HOST_USER` (your Gmail address)
- `EMAIL_HOST_PASSWORD` (16-character **Google App Password** — requires 2-Step Verification enabled on Gmail)
- `RESTAURANT_ADMIN_EMAIL` (receives kitchen & reservation alerts)

Test Gmail SMTP anytime:
```powershell
python manage.py send_test_email yourname@gmail.com
```

## Deploy to Render (Free Tier Ready)

Includes `render.yaml`, `build.sh`, `Procfile`, `runtime.txt`, and `Dockerfile`:
1. Push this folder to a **GitHub** repository.
2. Go to [render.com](https://render.com) → **New → Blueprint** → connect your GitHub repo.
3. Add your `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, and `RESTAURANT_ADMIN_EMAIL` env vars.
4. Click **Apply** — Render runs `build.sh` (installs dependencies, collects static files, migrates, seeds South Indian menu) and boots Gunicorn automatically!
