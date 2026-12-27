
import os
import uuid
import hmac
import hashlib
import secrets

from decimal import Decimal, InvalidOperation
from datetime import datetime, timedelta, timezone

from flask import Flask, jsonify, request, render_template, session
from dotenv import load_dotenv

load_dotenv()


# =====================================================
# 1. APP CONFIGURATION
# =====================================================

app = Flask(__name__)

app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-only-change-me")

app.config["MAX_CONTENT_LENGTH"] = 6 * 1024 * 1024
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = (
    os.getenv("FLASK_ENV") == "production"
)

SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY", "")
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")

RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID", "")
RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET", "")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
SHOPKEEPER_PASSWORD = os.getenv("SHOPKEEPER_PASSWORD", "")


# =====================================================
# 2. SUPABASE CONNECTION
# =====================================================

supabase = None
service_supabase = None

if SUPABASE_URL:
    try:
        from supabase import create_client

        if SUPABASE_ANON_KEY:
            supabase = create_client(
                SUPABASE_URL,
                SUPABASE_ANON_KEY
            )

        if SUPABASE_SERVICE_ROLE_KEY:
            service_supabase = create_client(
                SUPABASE_URL,
                SUPABASE_SERVICE_ROLE_KEY
            )

    except Exception:
        app.logger.exception("Supabase connection failed")


# =====================================================
# 3. DEMO PRODUCTS
# =====================================================

DEMO_PRODUCTS = [
    {
        "id": "p1",
        "name": "Brass Pooja Diya",
        "category": "Brass Pooja Items",
        "price": 249,
        "description": "Traditional brass oil lamp.",
        "image_url": "",
        "stock": 18
    },
    {
        "id": "p2",
        "name": "Pooja Thali Set",
        "category": "Pooja Essentials",
        "price": 499,
        "description": "Decorative pooja plate set.",
        "image_url": "",
        "stock": 10
    }
]


# =====================================================
# 4. COMMON FUNCTIONS
# =====================================================

def api_error(message, status=400):
    return jsonify({
        "success": False,
        "error": message
    }), status


def shopkeeper_session_required():
    return session.get("shopkeeper_logged_in") is True


def get_database():
    return service_supabase or supabase


def get_service_database():
    return service_supabase


def get_razorpay_client():
    import razorpay

    return razorpay.Client(
        auth=(
            RAZORPAY_KEY_ID,
            RAZORPAY_KEY_SECRET
        )
    )


def generate_pickup_pin():
    """Generate a four-digit PIN and return its hash and expiry."""

    pin = f"{secrets.randbelow(10000):04d}"

    pin_hash = hashlib.sha256(
        pin.encode()
    ).hexdigest()

    expiry = (
        datetime.now(timezone.utc)
        + timedelta(hours=48)
    ).isoformat()

    return pin, pin_hash, expiry


# =====================================================
# 5. HOME PAGE
# =====================================================

@app.get("/")
def home():
    return render_template(
        "index.html",
        shop_name=os.getenv(
            "SHOP_NAME",
            "Shree Pooja Stores"
        )
    )


@app.get("/shopkeeper")
def shopkeeper():
    return render_template(
        "shopkeeper.html",
        shop_name=os.getenv(
            "SHOP_NAME",
            "Shree Pooja Stores"
        )
    )


# =====================================================
# 6. SHOPKEEPER LOGIN
# =====================================================

@app.post("/api/shopkeeper/login")
def shopkeeper_login():

    data = request.get_json(silent=True) or {}
    password = str(data.get("password", ""))

    if not SHOPKEEPER_PASSWORD:
        return api_error(
            "Set SHOPKEEPER_PASSWORD in your .env file first.",
            503
        )

    if not hmac.compare_digest(
        password,
        SHOPKEEPER_PASSWORD
    ):
        return api_error(
            "Incorrect shopkeeper password.",
            401
        )

    session.clear()
    session["shopkeeper_logged_in"] = True

    return jsonify({
        "success": True,
        "message": "Shopkeeper login successful."
    })


@app.post("/api/shopkeeper/logout")
def shopkeeper_logout():

    session.clear()

    return jsonify({
        "success": True
    })


# =====================================================
# 7. HEALTH CHECK
# =====================================================

@app.get("/api/health")
def health():

    return jsonify({
        "status": "ok",
        "supabase_configured": bool(supabase),
        "service_supabase_configured": bool(service_supabase),
        "razorpay_configured": bool(
            RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET
        )
    })


# =====================================================
# 8. DISPLAY PRODUCTS
# =====================================================

@app.get("/api/products")
def products():

    category = request.args.get("category")

    if supabase:
        try:
            query = (
                supabase.table("products")
                .select("*")
                .eq("is_active", True)
            )

            if category:
                query = query.eq("category", category)

            result = query.order(
                "created_at",
                desc=True
            ).execute()

            return jsonify(result.data or [])

        except Exception:
            app.logger.exception("Product fetch failed")

            return api_error(
                "Could not load products from database.",
                503
            )

    result = DEMO_PRODUCTS

    if category:
        result = [
            p for p in result
            if p["category"] == category
        ]

    return jsonify(result)


# =====================================================
# 9. ADD PRODUCT
# =====================================================

@app.post("/api/products")
def create_product():

    if not shopkeeper_session_required():
        return api_error(
            "Please log in as shopkeeper first.",
            401
        )

    if not service_supabase:
        return api_error(
            "Supabase service-role key is not configured.",
            503
        )

    name = (request.form.get("name") or "").strip()
    category = (request.form.get("category") or "").strip()
    description = (request.form.get("description") or "").strip()
    image = request.files.get("image")

    try:
        price = Decimal(request.form.get("price", ""))
        stock = int(request.form.get("stock", ""))

    except (InvalidOperation, TypeError, ValueError):
        return api_error(
            "Enter a valid price and stock quantity."
        )

    if not name or not category:
        return api_error(
            "Product name and category are required."
        )

    if not price.is_finite():
        return api_error("Invalid product price.")

    if price < 0 or stock < 0:
        return api_error(
            "Price and stock cannot be negative."
        )

    if price > Decimal("99999999"):
        return api_error("Price is too large.")

    image_url = None

    if image and image.filename:

        allowed_types = {
            "image/jpeg": "jpg",
            "image/png": "png",
            "image/webp": "webp"
        }

        extension = allowed_types.get(image.mimetype)

        if not extension:
            return api_error(
                "Use a JPG, PNG, or WEBP image."
            )

        image_bytes = image.read()

        if not image_bytes:
            return api_error(
                "The selected image is empty."
            )

        if len(image_bytes) > 5 * 1024 * 1024:
            return api_error(
                "Image must be 5 MB or smaller."
            )

        object_path = (
            f"products/{uuid.uuid4().hex}.{extension}"
        )

        try:
            service_supabase.storage.from_(
                "product-images"
            ).upload(
                object_path,
                image_bytes,
                file_options={
                    "content-type": image.mimetype,
                    "upsert": "false"
                }
            )

            image_url = (
                service_supabase.storage
                .from_("product-images")
                .get_public_url(object_path)
            )

        except Exception as exc:
            app.logger.exception("Image upload failed")

            return api_error(
                f"Image upload failed: {str(exc)}",
                503
            )

    product_record = {
        "name": name,
        "category": category,
        "description": description,
        "price": float(price),
        "stock": stock,
        "image_url": image_url,
        "is_active": True
    }

    try:
        result = (
            service_supabase.table("products")
            .insert(product_record)
            .execute()
        )

        saved = (
            result.data[0]
            if result.data
            else product_record
        )

        return jsonify({
            "success": True,
            "message": "Product saved successfully.",
            "product": saved
        }), 201

    except Exception as exc:
        app.logger.exception("Product insert failed")

        return api_error(
            f"Could not save product: {str(exc)}",
            503
        )


# =====================================================
# 10. AI ASSISTANT - GEMINI API
# =====================================================

@app.post("/api/ai")
def ai_assistant():

    data = request.get_json(silent=True) or {}
    question = data.get("question", "")

    if not isinstance(question, str):
        return api_error("Invalid question.")

    question = question.strip()

    if not question:
        return api_error("Please enter a question.")

    if len(question) > 1500:
        return api_error(
            "Please keep your question under 1500 characters."
        )

    if not GEMINI_API_KEY:
        return api_error(
            "AI assistant is not configured. Please contact the shop.",
            503
        )

    language_names = {
        "en": "English",
        "kn": "Kannada",
        "hi": "Hindi"
    }

    language = data.get("language", "en")

    if language not in language_names:
        language = "en"

    language_name = language_names[language]

    product = data.get("product") or {}

    if not isinstance(product, dict):
        product = {}

    product_name = str(
        product.get("name", "Not specified")
    )[:150]

    product_description = str(
        product.get("description", "Not provided")
    )[:500]

    product_category = str(
        product.get("category", "Not specified")
    )[:100]

    try:
        from google import genai

        client = genai.Client(
            api_key=GEMINI_API_KEY
        )

        prompt = f"""
You are the official AI shopping assistant for Shree Pooja Stores,
an Indian shop selling pooja and devotional products.

YOUR RESPONSIBILITIES:
1. Answer customer questions about pooja products.
2. Explain product uses, traditional significance, care and gifting suitability.
3. Help customers understand which products may suit their needs.
4. Provide general information about Indian traditions and worship practices.
5. Be polite, respectful, friendly and concise.

LANGUAGE:
Always reply in {language_name}.
Do not switch languages unless the customer specifically requests it.

PRODUCT INFORMATION:
Name: {product_name}
Category: {product_category}
Description: {product_description}

IMPORTANT RULES:
- Use the supplied product information when answering product-specific questions.
- Never invent product specifications, prices, stock availability or delivery details.
- Do not invent religious or scriptural quotations.
- If you are unsure about a religious tradition, clearly say so.
- Distinguish general cultural practices from verified scriptural facts.
- Do not claim to have checked an order or payment.
- If a question is unrelated to the shop, politely guide the customer
  back to pooja products and shopping assistance.
- Keep answers easy to understand and reasonably short.

CUSTOMER QUESTION:
{question}
"""

        models_to_try = [
            "gemini-3.5-flash-lite",
            "gemini-3.8-flash"
        ]

        answer = None

        for model_name in models_to_try:
            try:
                app.logger.info(
                    "Trying Gemini model: %s",
                    model_name
                )

                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt
                )

                if response.text and response.text.strip():
                    answer = response.text.strip()
                    break

            except Exception:
                app.logger.exception(
                    "Gemini model %s failed",
                    model_name
                )

        if not answer:
            return api_error(
                "AI is temporarily busy. Please try again shortly.",
                503
            )

        return jsonify({
            "success": True,
            "answer": answer
        })

    except Exception:
        app.logger.exception("Gemini AI request failed")

        return api_error(
            "AI assistant is temporarily unavailable. Please try again.",
            503
        )


# =====================================================
# 11. CREATE CUSTOMER ORDER
# =====================================================

@app.post("/api/orders")
def create_order():

    data = request.get_json(silent=True) or {}

    required = [
        "customer_name",
        "phone",
        "items",
        "fulfilment"
    ]

    if any(not data.get(k) for k in required):
        return api_error(
            "Missing required order information."
        )

    customer_name = str(
        data["customer_name"]
    ).strip()

    phone = str(
        data["phone"]
    ).strip()

    if not customer_name or not phone:
        return api_error(
            "Enter your name and phone number."
        )

    fulfilment = data["fulfilment"]

    if fulfilment not in ("delivery", "pickup"):
        return api_error(
            "Invalid fulfilment method."
        )

    # PAYMENT METHOD

    payment_method = str(
        data.get("payment_method", "online")
    ).strip().lower()

    if payment_method not in ("online", "cash"):
        return api_error(
            "Invalid payment method."
        )

    # CASH IS ONLY AVAILABLE FOR SELF-PICKUP

    if payment_method == "cash" and fulfilment != "pickup":
        return api_error(
            "Cash payment is available only for self-pickup."
        )

    delivery_address = str(
        data.get("delivery_address") or ""
    ).strip()

    if fulfilment == "delivery" and not delivery_address:
        return api_error(
            "Enter your delivery address."
        )

    if (
        not isinstance(data["items"], list)
        or not data["items"]
    ):
        return api_error(
            "Your cart is empty."
        )

    db = get_service_database()

    if not db:
        return api_error(
            "Supabase service connection is unavailable.",
            503
        )

    order_id = str(uuid.uuid4())

    total = Decimal("0.00")
    item_rows = []

    try:

        # COMBINE DUPLICATE PRODUCTS

        product_quantities = {}

        for item in data["items"]:

            if not isinstance(item, dict):
                return api_error("Invalid cart item.")

            pid = str(
                item.get("product_id", "")
            ).strip()

            try:
                qty = int(item.get("quantity", 0))

            except (TypeError, ValueError):
                return api_error(
                    "Invalid item quantity."
                )

            if not pid or qty < 1 or qty > 100:
                return api_error(
                    "Invalid product or quantity."
                )

            product_quantities[pid] = (
                product_quantities.get(pid, 0) + qty
            )

        # FETCH ACTUAL DATABASE PRICES AND STOCK

        for pid, qty in product_quantities.items():

            result = (
                db.table("products")
                .select("*")
                .eq("id", pid)
                .eq("is_active", True)
                .limit(1)
                .execute()
            )

            if not result.data:
                return api_error(
                    "A product in your cart is no longer available."
                )

            product = result.data[0]

            available_stock = int(product["stock"])

            if qty > available_stock:
                return api_error(
                    f"Only {available_stock} units of "
                    f"{product['name']} are available. "
                    f"You requested {qty}."
                )

            unit_price = Decimal(str(product["price"]))

            total += unit_price * qty

            item_rows.append({
                "product_id": pid,
                "quantity": qty,
                "unit_price": float(unit_price)
            })

        total = total.quantize(Decimal("0.01"))

        if total <= 0:
            return api_error("Invalid order amount.")

        # CREATE ORDER

        record = {
            "id": order_id,
            "customer_name": customer_name,
            "phone": phone,
            "fulfilment": fulfilment,
            "payment_method": payment_method,
            "delivery_address": (
                delivery_address
                if fulfilment == "delivery"
                else None
            ),
            "status": "pending_payment",
            "payment_status": "pending",
            "total_amount": float(total)
        }

        db.table("orders").insert(record).execute()

        # SAVE ORDER ITEMS

        for row in item_rows:
            row["order_id"] = order_id

        try:
            db.table("order_items").insert(
                item_rows
            ).execute()

        except Exception:
            db.table("orders").delete().eq(
                "id",
                order_id
            ).execute()

            raise

        if payment_method == "cash":

            message = (
                "Pickup order created successfully. "
                "Please pay cash at the shop when collecting your order."
            )

        else:

            message = (
                "Order created. Complete online payment to confirm it."
            )

        return jsonify({
            "success": True,
            "order_id": order_id,
            "amount": float(total),
            "currency": "INR",
            "payment_method": payment_method,
            "payment_status": "pending",
            "message": message
        }), 201

    except Exception:
        app.logger.exception("Order creation failed")

        return api_error(
            "Could not create order.",
            503
        )


# =====================================================
# 12. SHOPKEEPER: GET CUSTOMER ORDERS
# =====================================================

@app.get("/api/shopkeeper/orders")
def get_shopkeeper_orders():

    if not shopkeeper_session_required():
        return api_error(
            "Please log in as shopkeeper first.",
            401
        )

    db = get_service_database()

    if not db:
        return api_error(
            "Supabase service connection is unavailable.",
            503
        )

    try:

        orders_result = (
            db.table("orders")
            .select("*")
            .order("created_at", desc=True)
            .execute()
        )

        orders = orders_result.data or []

        if not orders:
            return jsonify({
                "success": True,
                "orders": []
            })

        order_ids = [
            str(order["id"])
            for order in orders
        ]

        # FETCH ORDER ITEMS

        items_result = (
            db.table("order_items")
            .select("*")
            .in_("order_id", order_ids)
            .execute()
        )

        order_items = items_result.data or []

        # FETCH PRODUCT NAMES

        product_ids = list({
            str(item["product_id"])
            for item in order_items
            if item.get("product_id")
        })

        product_names = {}

        if product_ids:

            products_result = (
                db.table("products")
                .select("id,name")
                .in_("id", product_ids)
                .execute()
            )

            for product in products_result.data or []:
                product_names[str(product["id"])] = (
                    product.get("name", "Product")
                )

        # GROUP ITEMS BY ORDER

        items_by_order = {}

        for item in order_items:

            oid = str(item["order_id"])

            if oid not in items_by_order:
                items_by_order[oid] = []

            pid = str(item.get("product_id", ""))

            items_by_order[oid].append({
                "product_id": pid,
                "product_name": product_names.get(
                    pid,
                    "Product"
                ),
                "quantity": item.get("quantity", 0),
                "unit_price": item.get("unit_price", 0)
            })

        # BUILD RESPONSE WITHOUT SENSITIVE PIN HASH

        response_orders = []

        for order in orders:

            oid = str(order["id"])

            response_orders.append({
                "id": oid,
                "customer_name": order.get("customer_name"),
                "phone": order.get("phone"),
                "fulfilment": order.get("fulfilment"),
                "delivery_address": order.get("delivery_address"),
                "status": order.get("status"),
                "payment_status": order.get("payment_status"),
                "payment_method": order.get(
                    "payment_method",
                    "online"
                ),
                "total_amount": order.get("total_amount"),
                "created_at": order.get("created_at"),
                "items": items_by_order.get(oid, [])
            })

        return jsonify({
            "success": True,
            "orders": response_orders
        })

    except Exception:
        app.logger.exception(
            "Shopkeeper order fetch failed"
        )

        return api_error(
            "Could not load customer orders.",
            503
        )


# =====================================================
# 13. SHOPKEEPER: MARK CASH ORDER AS PAID
# =====================================================

@app.post("/api/shopkeeper/orders/mark-cash-paid")
def mark_cash_order_paid():

    if not shopkeeper_session_required():
        return api_error(
            "Please log in as shopkeeper first.",
            401
        )

    data = request.get_json(silent=True) or {}

    order_id = str(
        data.get("order_id", "")
    ).strip()

    if not order_id:
        return api_error("Order ID is required.")

    db = get_service_database()

    if not db:
        return api_error(
            "Supabase service connection is unavailable.",
            503
        )

    try:

        result = (
            db.table("orders")
            .select("*")
            .eq("id", order_id)
            .limit(1)
            .execute()
        )

        if not result.data:
            return api_error(
                "Order not found.",
                404
            )

        order = result.data[0]

        if order.get("fulfilment") != "pickup":
            return api_error(
                "Cash payment is only allowed for pickup orders."
            )

        if order.get("payment_method") != "cash":
            return api_error(
                "This is not a cash payment order."
            )

        if order.get("payment_status") != "pending":
            return api_error(
                "This order is not awaiting cash payment."
            )

        if order.get("status") != "pending_payment":
            return api_error(
                "This order cannot be marked as paid."
            )

        # GENERATE PIN

        pickup_pin, pin_hash, expiry = generate_pickup_pin()

        update_record = {
            "payment_status": "paid",
            "status": "confirmed",
            "pickup_pin_hash": pin_hash,
            "pickup_pin_expires_at": expiry
        }

        update_result = (
            db.table("orders")
            .update(update_record)
            .eq("id", order_id)
            .eq("payment_method", "cash")
            .eq("payment_status", "pending")
            .eq("status", "pending_payment")
            .select("id")
            .execute()
        )

        if not update_result.data:
            return api_error(
                "This order was already updated. Refresh the orders list.",
                409
            )

        return jsonify({
            "success": True,
            "message": "Cash payment marked as paid successfully.",
            "order_id": order_id,
            "pickup_pin_demo": pickup_pin
        })

    except Exception:
        app.logger.exception(
            "Cash payment update failed"
        )

        return api_error(
            "Could not mark cash payment as paid.",
            503
        )


# =====================================================
# 14. CREATE RAZORPAY ORDER
# =====================================================

@app.post("/api/payments/razorpay/order")
def razorpay_order():

    data = request.get_json(silent=True) or {}

    internal_order_id = str(
        data.get("order_id", "")
    ).strip()

    if not RAZORPAY_KEY_ID or not RAZORPAY_KEY_SECRET:
        return api_error(
            "Razorpay keys are not configured in .env.",
            503
        )

    db = get_service_database()

    if not db:
        return api_error(
            "Supabase service connection is unavailable.",
            503
        )

    if not internal_order_id:
        return api_error("Order ID is required.")

    try:

        result = (
            db.table("orders")
            .select("*")
            .eq("id", internal_order_id)
            .limit(1)
            .execute()
        )

        if not result.data:
            return api_error(
                "Order not found.",
                404
            )

        order = result.data[0]

        if order.get("payment_method", "online") != "online":
            return api_error(
                "This order uses cash payment, not Razorpay."
            )

        if order.get("payment_status") != "pending":
            return api_error(
                "This order is not awaiting payment."
            )

        if order.get("status") != "pending_payment":
            return api_error(
                "This order cannot be paid."
            )

        amount_paise = int(
            Decimal(str(order["total_amount"])) * 100
        )

        if amount_paise <= 0:
            return api_error("Invalid order amount.")

        if order.get("razorpay_order_id"):
            return jsonify({
                "success": True,
                "key_id": RAZORPAY_KEY_ID,
                "razorpay_order_id": order["razorpay_order_id"],
                "amount": amount_paise,
                "currency": "INR"
            })

        client = get_razorpay_client()

        rp_order = client.order.create({
            "amount": amount_paise,
            "currency": "INR",
            "receipt": internal_order_id[:40],
            "notes": {
                "internal_order_id": internal_order_id
            }
        })

        razorpay_order_id = rp_order["id"]

        db.table("orders").update({
            "razorpay_order_id": razorpay_order_id
        }).eq(
            "id",
            internal_order_id
        ).eq(
            "payment_status",
            "pending"
        ).eq(
            "payment_method",
            "online"
        ).execute()

        return jsonify({
            "success": True,
            "key_id": RAZORPAY_KEY_ID,
            "razorpay_order_id": razorpay_order_id,
            "amount": amount_paise,
            "currency": "INR"
        })

    except Exception:
        app.logger.exception(
            "Razorpay order creation failed"
        )

        return api_error(
            "Could not start Razorpay payment.",
            503
        )


# =====================================================
# 15. VERIFY RAZORPAY PAYMENT
# =====================================================

@app.post("/api/payments/razorpay/verify")
def verify_payment():

    data = request.get_json(silent=True) or {}

    required = [
        "razorpay_order_id",
        "razorpay_payment_id",
        "razorpay_signature",
        "order_id"
    ]

    if any(not data.get(k) for k in required):
        return api_error(
            "Missing payment verification details."
        )

    if not RAZORPAY_KEY_ID or not RAZORPAY_KEY_SECRET:
        return api_error(
            "Razorpay is not configured.",
            503
        )

    db = get_service_database()

    if not db:
        return api_error(
            "Supabase service connection is unavailable.",
            503
        )

    try:

        internal_order_id = str(data["order_id"])
        razorpay_order_id = str(data["razorpay_order_id"])
        razorpay_payment_id = str(data["razorpay_payment_id"])
        razorpay_signature = str(data["razorpay_signature"])

        result = (
            db.table("orders")
            .select("*")
            .eq("id", internal_order_id)
            .limit(1)
            .execute()
        )

        if not result.data:
            return api_error(
                "Internal order not found.",
                404
            )

        order = result.data[0]

        if order.get("payment_method", "online") != "online":
            return api_error(
                "This order uses cash payment."
            )

        if order.get("payment_status") == "paid":

            if (
                order.get("razorpay_payment_id")
                == razorpay_payment_id
            ):
                return jsonify({
                    "verified": True,
                    "message": "Payment was already verified."
                })

            return api_error(
                "This order has already been paid."
            )

        if order.get("payment_status") != "pending":
            return api_error(
                "This order is not awaiting payment."
            )

        if order.get("razorpay_order_id") != razorpay_order_id:
            return api_error(
                "Razorpay order does not match the internal order.",
                400
            )

        # VERIFY SIGNATURE

        body = (
            f"{razorpay_order_id}|"
            f"{razorpay_payment_id}"
        )

        expected_signature = hmac.new(
            RAZORPAY_KEY_SECRET.encode(),
            body.encode(),
            hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(
            expected_signature,
            razorpay_signature
        ):
            return api_error(
                "Invalid Razorpay payment signature.",
                400
            )

        # VERIFY DIRECTLY WITH RAZORPAY

        client = get_razorpay_client()

        payment = client.payment.fetch(
            razorpay_payment_id
        )

        expected_amount = int(
            Decimal(str(order["total_amount"])) * 100
        )

        if payment.get("order_id") != razorpay_order_id:
            return api_error(
                "Payment belongs to a different Razorpay order."
            )

        if int(payment.get("amount", 0)) != expected_amount:
            return api_error(
                "Payment amount does not match the order."
            )

        if payment.get("currency") != "INR":
            return api_error(
                "Invalid payment currency."
            )

        if payment.get("status") != "captured":
            return api_error(
                "Payment has not been captured yet.",
                409
            )

        # GENERATE PICKUP PIN FOR ONLINE PICKUP ORDERS

        pickup_pin = None

        update_record = {
            "payment_status": "paid",
            "status": "confirmed",
            "razorpay_payment_id": razorpay_payment_id
        }

        if order.get("fulfilment") == "pickup":

            pickup_pin, pin_hash, expiry = generate_pickup_pin()

            update_record.update({
                "pickup_pin_hash": pin_hash,
                "pickup_pin_expires_at": expiry
            })

        update_result = (
            db.table("orders")
            .update(update_record)
            .eq("id", internal_order_id)
            .eq("payment_status", "pending")
            .eq("payment_method", "online")
            .select("id")
            .execute()
        )

        if not update_result.data:

            latest = (
                db.table("orders")
                .select("*")
                .eq("id", internal_order_id)
                .limit(1)
                .execute()
            )

            if (
                latest.data
                and latest.data[0].get("payment_status") == "paid"
                and latest.data[0].get("razorpay_payment_id")
                == razorpay_payment_id
            ):
                return jsonify({
                    "verified": True,
                    "message": "Payment was already verified."
                })

            return api_error(
                "Order status changed. Please contact the shop.",
                409
            )

        return jsonify({
            "verified": True,
            "pickup_pin_demo": pickup_pin,
            "message": "Payment verified successfully."
        })

    except Exception:
        app.logger.exception(
            "Razorpay payment verification failed"
        )

        return api_error(
            "Could not verify payment. Please contact the shop.",
            503
        )


# =====================================================
# 16. VERIFY PICKUP PIN
# =====================================================

@app.post("/api/orders/verify-pickup")
def verify_pickup():

    if not shopkeeper_session_required():
        return api_error(
            "Please log in as shopkeeper first.",
            401
        )

    data = request.get_json(silent=True) or {}

    order_id = str(
        data.get("order_id", "")
    ).strip()

    pin = str(
        data.get("pin", "")
    ).strip()

    if not order_id:
        return api_error("Order ID is required.")

    if len(pin) != 4 or not pin.isdigit():
        return api_error(
            "Enter a valid 4-digit PIN."
        )

    db = get_service_database()

    if not db:
        return api_error(
            "Connect Supabase before verifying pickup orders.",
            503
        )

    try:

        result = (
            db.table("orders")
            .select("*")
            .eq("id", order_id)
            .limit(1)
            .execute()
        )

        if not result.data:
            return api_error(
                "Pickup order not found.",
                404
            )

        order = result.data[0]

        if order.get("fulfilment") != "pickup":
            return api_error(
                "This is not a pickup order."
            )

        if order.get("payment_status") != "paid":
            return api_error(
                "This order has not been paid."
            )

        if order.get("status") == "collected":
            return api_error(
                "This order has already been collected."
            )

        if not order.get("pickup_pin_hash"):
            return api_error(
                "Pickup PIN is unavailable."
            )

        expires = order.get("pickup_pin_expires_at")

        if not expires:
            return api_error(
                "Pickup PIN expiry is unavailable."
            )

        expiry_time = datetime.fromisoformat(
            expires.replace("Z", "+00:00")
        )

        if expiry_time < datetime.now(timezone.utc):
            return api_error(
                "This pickup PIN has expired."
            )

        submitted_hash = hashlib.sha256(
            pin.encode()
        ).hexdigest()

        if not hmac.compare_digest(
            submitted_hash,
            order.get("pickup_pin_hash") or ""
        ):
            return api_error("Incorrect PIN.")

        # MARK AS COLLECTED AND CLEAR PIN

        update_result = (
            db.table("orders")
            .update({
                "status": "collected",
                "collected_at": datetime.now(
                    timezone.utc
                ).isoformat(),
                "pickup_pin_hash": None
            })
            .eq("id", order_id)
            .eq("status", order["status"])
            .eq("payment_status", "paid")
            .eq("fulfilment", "pickup")
            .select("id")
            .execute()
        )

        if not update_result.data:
            return api_error(
                "Order status changed. Please check again.",
                409
            )

        return jsonify({
            "verified": True,
            "message": "Pickup verified. You can now mark the order as delivered."
        })

    except Exception:
        app.logger.exception(
            "Pickup verification failed"
        )

        return api_error(
            "Could not verify pickup PIN.",
            503
        )


# =====================================================
# 17. SHOPKEEPER: MARK ORDER AS DELIVERED
# =====================================================

@app.post("/api/shopkeeper/orders/mark-delivered")
def mark_order_delivered():

    if not shopkeeper_session_required():
        return api_error(
            "Please log in as shopkeeper first.",
            401
        )

    data = request.get_json(silent=True) or {}

    order_id = str(
        data.get("order_id", "")
    ).strip()

    if not order_id:
        return api_error(
            "Order ID is required."
        )

    db = get_service_database()

    if not db:
        return api_error(
            "Supabase service connection is unavailable.",
            503
        )

    try:

        # FETCH ORDER

        result = (
            db.table("orders")
            .select("*")
            .eq("id", order_id)
            .limit(1)
            .execute()
        )

        if not result.data:
            return api_error(
                "Order not found.",
                404
            )

        order = result.data[0]

        # ONLY SELF-PICKUP ORDERS

        if order.get("fulfilment") != "pickup":
            return api_error(
                "This action is only available for self-pickup orders."
            )

        # PAYMENT MUST BE COMPLETED

        if order.get("payment_status") != "paid":
            return api_error(
                "This order has not been paid."
            )

        # PICKUP PIN MUST ALREADY BE VERIFIED

        if order.get("status") != "collected":
            return api_error(
                "Verify the customer's pickup PIN before marking the order as delivered."
            )

        # UPDATE STATUS

        update_result = (
            db.table("orders")
            .update({
                "status": "delivered",
                "delivered_at": datetime.now(
                    timezone.utc
                ).isoformat()
            })
            .eq("id", order_id)
            .eq("fulfilment", "pickup")
            .eq("payment_status", "paid")
            .eq("status", "collected")
            .select("id")
            .execute()
        )

        if not update_result.data:
            return api_error(
                "Order status changed. Refresh the orders list.",
                409
            )

        return jsonify({
            "success": True,
            "message": "Order successfully marked as delivered.",
            "order_id": order_id
        })

    except Exception:
        app.logger.exception(
            "Mark delivered failed"
        )

        return api_error(
            "Could not mark the order as delivered.",
            503
        )


# =====================================================
# 18. RUN APPLICATION
# =====================================================

if __name__ == "__main__":

    app.run(
        debug=True,
        use_reloader=False,
        port=5000
    )
