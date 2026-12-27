
document.addEventListener("DOMContentLoaded", () => {

    // ==========================================
    // 1. GET HTML ELEMENTS
    // ==========================================

    const loginForm = document.getElementById("shopkeeperLoginForm");
    const loginSection = document.getElementById("shopkeeperLoginSection");
    const dashboard = document.getElementById("shopkeeperDashboard");

    const loginResult = document.getElementById("loginResult");
    const productResult = document.getElementById("productResult");
    const pickupResult = document.getElementById("pickupResult");

    const productForm = document.getElementById("productForm");
    const pickupForm = document.getElementById("pickupForm");

    const logoutButton = document.getElementById("shopkeeperLogout");
    const addProductButton = document.getElementById("addProductButton");

    const refreshOrdersButton = document.getElementById("refreshOrdersButton");
    const ordersMessage = document.getElementById("ordersMessage");
    const ordersList = document.getElementById("ordersList");

    const cashPaymentMessage = document.getElementById("cashPaymentMessage");


    // ==========================================
    // 2. COMMON FUNCTIONS
    // ==========================================

    function showMessage(element, message, success = false) {

        if (!element) return;

        element.textContent = message;

        element.className = success
            ? "mt-3 text-success"
            : "mt-3 text-danger";
    }


    function showCashPaymentMessage(message, success = true) {

        if (!cashPaymentMessage) return;

        cashPaymentMessage.textContent = message;

        cashPaymentMessage.className = success
            ? "alert alert-success mt-3"
            : "alert alert-danger mt-3";
    }


    function escapeHTML(value) {

        return String(value == null ? "" : value).replace(/[&<>"']/g, character => {

            const replacements = {
                "&": "&amp;",
                "<": "&lt;",
                ">": "&gt;",
                '"': "&quot;",
                "'": "&#39;"
            };

            return replacements[character];
        });
    }


    function formatPrice(value) {

        const amount = Number(value);

        if (!Number.isFinite(amount)) {
            return "₹0.00";
        }

        return new Intl.NumberFormat("en-IN", {
            style: "currency",
            currency: "INR"
        }).format(amount);
    }


    function showDashboard() {

        if (loginSection) loginSection.hidden = true;
        if (dashboard) dashboard.hidden = false;
    }


    function showLogin() {

        if (loginSection) loginSection.hidden = false;
        if (dashboard) dashboard.hidden = true;
    }


    async function getResponseData(response) {

        try {
            return await response.json();
        } catch (error) {
            return {};
        }
    }


    // ==========================================
    // 3. LOAD CUSTOMER ORDERS
    // ==========================================

    async function loadOrders() {

        if (!ordersList || !ordersMessage) return;

        ordersMessage.textContent = "Loading customer orders...";
        ordersMessage.className = "mt-3 text-muted";

        ordersList.innerHTML = "";

        if (refreshOrdersButton) {
            refreshOrdersButton.disabled = true;
            refreshOrdersButton.textContent = "Loading...";
        }

        try {

            const response = await fetch("/api/shopkeeper/orders", {
                method: "GET",
                credentials: "same-origin"
            });

            const data = await getResponseData(response);

            if (response.status === 401) {

                showMessage(
                    ordersMessage,
                    "Please log in as shopkeeper to view orders."
                );

                showLogin();
                return;
            }

            if (!response.ok) {

                showMessage(
                    ordersMessage,
                    data.error || "Could not load customer orders."
                );

                return;
            }

            const orders = Array.isArray(data.orders) ? data.orders : [];

            if (orders.length === 0) {

                showMessage(
                    ordersMessage,
                    "No customer orders have been placed yet.",
                    true
                );

                return;
            }

            ordersMessage.textContent = orders.length + " order(s) found.";
            ordersMessage.className = "mt-3 text-success";


            ordersList.innerHTML = orders.map(order => {

                const items = Array.isArray(order.items) ? order.items : [];

                const itemHTML = items.map(item => {

                    const productName = escapeHTML(
                        item.product_name || "Product"
                    );

                    const quantity = Number(item.quantity) || 0;
                    const unitPrice = Number(item.unit_price) || 0;

                    return `
                        <li class="mb-2">
                            ${productName}

                            <span class="text-muted">
                                × ${quantity}
                            </span>

                            <span class="float-end">
                                ${formatPrice(unitPrice * quantity)}
                            </span>
                        </li>
                    `;

                }).join("");


                const fulfilment = String(
                    order.fulfilment || ""
                ).toLowerCase();

                const isDelivery = fulfilment === "delivery";

                const fulfilmentLabel = isDelivery
                    ? "Home Delivery"
                    : "Self-pickup";


                const addressHTML = isDelivery
                    ? `
                        <div class="mt-3 p-3 bg-light rounded">
                            <strong>Delivery Address</strong>
                            <p class="mb-0 mt-2">
                                ${escapeHTML(order.delivery_address || "Address not available")}
                            </p>
                        </div>
                    `
                    : `
                        <div class="mt-3 p-3 bg-light rounded">
                            <strong>Collection Method:</strong>
                            Self-pickup
                        </div>
                    `;


                const createdAt = order.created_at
                    ? new Date(order.created_at).toLocaleString("en-IN")
                    : "Not available";


                const statusRaw = String(
                    order.status || "unknown"
                ).toLowerCase();


                const status = escapeHTML(
                    statusRaw.replace(/_/g, " ")
                );


                const paymentStatusRaw = String(
                    order.payment_status || "unknown"
                ).toLowerCase();


                const paymentStatus = escapeHTML(
                    paymentStatusRaw.replace(/_/g, " ")
                );


                const paymentMethod = String(
                    order.payment_method || "online"
                ).toLowerCase();


                const paymentMethodLabel = paymentMethod === "cash"
                    ? "Cash at shop"
                    : "Online (Razorpay)";


                const totalAmount = formatPrice(order.total_amount);


                // ==========================================
                // MARK CASH ORDER AS PAID
                // ==========================================

                const canMarkAsPaid =
                    paymentMethod === "cash" &&
                    !isDelivery &&
                    paymentStatusRaw === "pending_payment";


                const markPaidButton = canMarkAsPaid
                    ? `
                        <button
                            type="button"
                            class="btn btn-success btn-sm mark-cash-paid-btn mt-3"
                            data-order-id="${escapeHTML(order.id)}">
                            Mark as Paid
                        </button>
                    `
                    : "";


                // ==========================================
                // MARK PICKUP ORDER AS DELIVERED
                // ==========================================

                const canMarkAsDelivered =
                    !isDelivery &&
                    fulfilment === "pickup" &&
                    paymentStatusRaw === "paid" &&
                    statusRaw === "collected";


                const markDeliveredButton = canMarkAsDelivered
                    ? `
                        <button
                            type="button"
                            class="btn btn-primary btn-sm mark-delivered-btn mt-3"
                            data-order-id="${escapeHTML(order.id)}">
                            Mark as Delivered
                        </button>
                    `
                    : "";


                return `
                    <div class="card mb-4 shadow-sm">
                        <div class="card-body">

                            <div class="d-flex justify-content-between flex-wrap gap-2">

                                <h5 class="card-title">Customer Order</h5>

                                <span class="badge bg-primary">
                                    ${escapeHTML(fulfilmentLabel)}
                                </span>

                            </div>

                            <hr>

                            <p>
                                <strong>Order ID:</strong><br>
                                <small>${escapeHTML(order.id)}</small>
                            </p>

                            <p>
                                <strong>Customer:</strong>
                                ${escapeHTML(order.customer_name)}
                            </p>

                            <p>
                                <strong>Phone:</strong>
                                ${escapeHTML(order.phone)}
                            </p>

                            <p>
                                <strong>Order Date:</strong>
                                ${escapeHTML(createdAt)}
                            </p>

                            ${addressHTML}

                            <hr>

                            <h6>Ordered Products</h6>

                            <ul class="list-unstyled mt-3">
                                ${itemHTML || "<li>No product details available.</li>"}
                            </ul>

                            <hr>

                            <div class="d-flex justify-content-between">
                                <strong>Total Amount</strong>
                                <strong>${totalAmount}</strong>
                            </div>

                            <div class="mt-3">

                                <p class="mb-1">
                                    <strong>Order Status:</strong>
                                    ${status}
                                </p>

                                <p class="mb-1">
                                    <strong>Payment Method:</strong>
                                    ${escapeHTML(paymentMethodLabel)}
                                </p>

                                <p class="mb-0">
                                    <strong>Payment Status:</strong>
                                    ${paymentStatus}
                                </p>

                                ${markPaidButton}

                                ${markDeliveredButton}

                            </div>

                        </div>
                    </div>
                `;

            }).join("");

        } catch (error) {

            console.error("Order loading error:", error);

            showMessage(
                ordersMessage,
                "Could not connect to the server while loading orders."
            );

        } finally {

            if (refreshOrdersButton) {
                refreshOrdersButton.disabled = false;
                refreshOrdersButton.textContent = "Refresh Orders";
            }

        }
    }


    // ==========================================
    // 4. MARK CASH ORDER AS PAID
    // ==========================================

    async function markCashOrderAsPaid(orderId, button) {

        if (!orderId || !button) return;

        const confirmed = window.confirm(
            "Have you received the full cash payment for this order?"
        );

        if (!confirmed) return;

        button.disabled = true;
        button.textContent = "Processing...";

        if (cashPaymentMessage) {
            cashPaymentMessage.className = "d-none";
            cashPaymentMessage.textContent = "";
        }

        try {

            const response = await fetch(
                "/api/shopkeeper/orders/mark-cash-paid",
                {
                    method: "POST",
                    credentials: "same-origin",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({
                        order_id: orderId
                    })
                }
            );

            const data = await getResponseData(response);

            if (response.status === 401) {

                showLogin();

                showCashPaymentMessage(
                    "Your session has expired. Please log in again.",
                    false
                );

                return;
            }

            if (!response.ok) {

                showCashPaymentMessage(
                    data.error || "Could not mark the order as paid.",
                    false
                );

                return;
            }

            if (data.pickup_pin_demo) {

                showCashPaymentMessage(
                    "Payment received successfully! Order ID: " +
                    orderId +
                    ". Customer pickup PIN: " +
                    data.pickup_pin_demo +
                    ". Please communicate this PIN to the customer. Save it now because it will not be displayed again.",
                    true
                );

            } else {

                showCashPaymentMessage(
                    data.message ||
                    "Payment marked as paid successfully, but no pickup PIN was returned. Check the backend response.",
                    true
                );

            }

            await loadOrders();

        } catch (error) {

            console.error("Cash payment error:", error);

            showCashPaymentMessage(
                "Server connection failed. Refresh orders and check payment status before trying again.",
                false
            );

        } finally {

            button.disabled = false;
            button.textContent = "Mark as Paid";

        }
    }


    // ==========================================
    // 5. MARK ORDER AS DELIVERED
    // ==========================================

    async function markOrderAsDelivered(orderId, button) {

        if (!orderId || !button) return;

        const confirmed = window.confirm(
            "Confirm that the customer has collected this order and you want to mark it as delivered?"
        );

        if (!confirmed) return;

        button.disabled = true;
        button.textContent = "Updating...";

        try {

            const response = await fetch(
                "/api/shopkeeper/orders/mark-delivered",
                {
                    method: "POST",
                    credentials: "same-origin",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({
                        order_id: orderId
                    })
                }
            );

            const data = await getResponseData(response);

            if (response.status === 401) {

                showLogin();

                showMessage(
                    ordersMessage,
                    "Your session has expired. Please log in again."
                );

                return;
            }

            if (!response.ok) {

                showMessage(
                    ordersMessage,
                    data.error || "Could not mark the order as delivered."
                );

                return;
            }

            showMessage(
                ordersMessage,
                data.message || "Order successfully marked as delivered!",
                true
            );

            // Reload orders to display the updated status.
            await loadOrders();

        } catch (error) {

            console.error("Mark delivered error:", error);

            showMessage(
                ordersMessage,
                "Could not connect to the server. Please refresh and check the order status."
            );

        } finally {

            button.disabled = false;
            button.textContent = "Mark as Delivered";

        }
    }


    // ==========================================
    // 6. HANDLE ORDER BUTTONS
    // ==========================================

    if (ordersList) {

        ordersList.addEventListener("click", event => {

            const target = event.target;

            if (!target || typeof target.closest !== "function") {
                return;
            }


            // Mark as Paid

            const paidButton = target.closest(".mark-cash-paid-btn");

            if (paidButton && ordersList.contains(paidButton)) {

                markCashOrderAsPaid(
                    paidButton.dataset.orderId,
                    paidButton
                );

                return;
            }


            // Mark as Delivered

            const deliveredButton = target.closest(".mark-delivered-btn");

            if (deliveredButton && ordersList.contains(deliveredButton)) {

                markOrderAsDelivered(
                    deliveredButton.dataset.orderId,
                    deliveredButton
                );

                return;
            }

        });

    }


    // ==========================================
    // 7. SHOPKEEPER LOGIN
    // ==========================================

    if (loginForm) {

        loginForm.addEventListener("submit", async event => {

            event.preventDefault();

            const passwordInput = document.getElementById("shopkeeperPassword");

            if (!passwordInput) {
                showMessage(loginResult, "Password field was not found.");
                return;
            }

            const password = passwordInput.value;

            showMessage(
                loginResult,
                "Verifying login...",
                true
            );

            try {

                const response = await fetch("/api/shopkeeper/login", {
                    method: "POST",
                    credentials: "same-origin",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({
                        password: password
                    })
                });

                const data = await getResponseData(response);

                if (!response.ok) {

                    showMessage(
                        loginResult,
                        data.error || "Login failed."
                    );

                    return;
                }

                loginForm.reset();

                showDashboard();

                showMessage(
                    productResult,
                    "Welcome! You can now manage your products.",
                    true
                );

                await loadOrders();

            } catch (error) {

                console.error("Login error:", error);

                showMessage(
                    loginResult,
                    "Could not connect to the server."
                );

            }

        });

    }


    // ==========================================
    // 8. SHOPKEEPER LOGOUT
    // ==========================================

    if (logoutButton) {

        logoutButton.addEventListener("click", async () => {

            try {

                const response = await fetch(
                    "/api/shopkeeper/logout",
                    {
                        method: "POST",
                        credentials: "same-origin"
                    }
                );

                if (!response.ok) {
                    throw new Error("Logout failed");
                }

                showLogin();

                if (productForm) {
                    productForm.reset();
                }

                if (pickupForm) {
                    pickupForm.reset();
                }

                if (ordersList) {
                    ordersList.innerHTML = "";
                }

                if (cashPaymentMessage) {
                    cashPaymentMessage.className = "d-none";
                    cashPaymentMessage.textContent = "";
                }

                showMessage(
                    loginResult,
                    "You have logged out successfully.",
                    true
                );

            } catch (error) {

                console.error("Logout error:", error);

                showMessage(
                    productResult,
                    "Logout failed. Please try again."
                );

            }

        });

    }


    // ==========================================
    // 9. REFRESH CUSTOMER ORDERS
    // ==========================================

    if (refreshOrdersButton) {

        refreshOrdersButton.addEventListener("click", () => {
            loadOrders();
        });

    }


    // ==========================================
    // 10. ADD PRODUCT
    // ==========================================

    if (productForm) {

        productForm.addEventListener("submit", async event => {

            event.preventDefault();

            const formData = new FormData(productForm);

            if (addProductButton) {
                addProductButton.disabled = true;
                addProductButton.textContent = "Saving Product...";
            }

            showMessage(
                productResult,
                "Uploading product details and image...",
                true
            );

            try {

                const response = await fetch("/api/products", {
                    method: "POST",
                    credentials: "same-origin",
                    body: formData
                });

                const data = await getResponseData(response);

                if (!response.ok) {

                    showMessage(
                        productResult,
                        data.error || "Could not add product."
                    );

                    return;
                }

                productForm.reset();

                showMessage(
                    productResult,
                    "Product added successfully!",
                    true
                );

            } catch (error) {

                console.error("Add product error:", error);

                showMessage(
                    productResult,
                    "Server connection failed. Please try again."
                );

            } finally {

                if (addProductButton) {
                    addProductButton.disabled = false;
                    addProductButton.textContent = "Add Product";
                }

            }

        });

    }


    // ==========================================
    // 11. VERIFY PICKUP PIN
    // ==========================================

    if (pickupForm) {

        pickupForm.addEventListener("submit", async event => {

            event.preventDefault();

            const orderIdInput = document.getElementById("pickupOrderId");
            const pinInput = document.getElementById("pickupPin");

            if (!orderIdInput || !pinInput) {

                showMessage(
                    pickupResult,
                    "Pickup form fields were not found."
                );

                return;
            }

            const orderId = orderIdInput.value.trim();
            const pin = pinInput.value.trim();

            if (!orderId || !pin) {

                showMessage(
                    pickupResult,
                    "Please enter the order ID and pickup PIN."
                );

                return;
            }

            showMessage(
                pickupResult,
                "Verifying customer pickup...",
                true
            );

            try {

                const response = await fetch(
                    "/api/orders/verify-pickup",
                    {
                        method: "POST",
                        credentials: "same-origin",
                        headers: {
                            "Content-Type": "application/json"
                        },
                        body: JSON.stringify({
                            order_id: orderId,
                            pin: pin
                        })
                    }
                );

                const data = await getResponseData(response);

                if (!response.ok) {

                    showMessage(
                        pickupResult,
                        data.error || "Pickup verification failed."
                    );

                    return;
                }

                pickupForm.reset();

                showMessage(
                    pickupResult,
                    data.message || "Pickup verified successfully. You can now mark the order as delivered from the orders list.",
                    true
                );

                await loadOrders();

            } catch (error) {

                console.error("Pickup verification error:", error);

                showMessage(
                    pickupResult,
                    "Could not contact the server."
                );

            }

        });

    }


    // ==========================================
    // 12. INITIAL PAGE STATE
    // ==========================================

    showLogin();

});
