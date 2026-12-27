# Pooja Store — Starter Project

A responsive single-shop Pooja products e-commerce starter.

## Stack
- Frontend: HTML, CSS, vanilla JavaScript + Bootstrap CDN
- Backend: Python Flask
- Database/Auth/Storage: Supabase (PostgreSQL)
- Payments: Razorpay integration scaffold (credentials required)
- AI: Gemini integration scaffold (API key required)
- Languages: English (default), Kannada, Hindi

## Features included
- Customer-facing product catalogue, search and category filtering
- Language selector (English/Kannada/Hindi) with persistent preference
- Product detail modal and AI product assistant UI
- Cart and checkout with home delivery / self-pickup choices
- Shopkeeper dashboard scaffold for adding products and viewing orders
- Supabase SQL schema with RLS policies
- Flask API scaffolding for products, orders, pickup PIN verification, AI and Razorpay
- Pickup PIN generation/verification design: generated server-side after verified payment;
  the customer receives the PIN and the shopkeeper verifies the customer-provided PIN.
  Do not expose the PIN in the shopkeeper dashboard in production.

## Quick start

### 1. Requirements
- Python 3.10+
- A Supabase project
- (Optional for live integrations) Razorpay account and Gemini API key

### 2. Configure environment
Copy `.env.example` to `.env` and fill in your values.

### 3. Supabase setup
In your Supabase project, open SQL Editor and run `supabase/schema.sql`.
Create a Storage bucket named `product-images` (public read access for product images).
For production, review all RLS policies and never put the Supabase service-role key in frontend code.

### 4. Install and run
```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000

### 5. Shopkeeper access
This starter includes a shopkeeper dashboard UI. Before production, implement proper
Supabase Auth role checks and protect every admin API route. Do not rely on hiding
the dashboard link in the browser as security.

## Important before accepting real orders
This is a starter codebase, not a production-ready store. Add and test:
- Supabase Auth signup/login, email/phone verification and role assignment
- Server-side authorization and full RLS policy review
- Razorpay order creation + signature verification + webhook verification
- Inventory reservation/decrement in a database transaction
- Delivery address validation, shipping charges and tax rules
- OTP/SMS provider for pickup PIN delivery; this starter displays a demo PIN only
  in development mode and does not send SMS
- Rate limiting, audit logs, backups, HTTPS and deployment secrets
- Refund/cancellation workflows and privacy/terms pages

Never mark an order paid based only on a frontend success message. The backend must
verify Razorpay signatures/webhooks before generating a pickup PIN.
