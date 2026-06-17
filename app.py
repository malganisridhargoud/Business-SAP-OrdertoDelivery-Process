# =========================================================
# SIMPLE ORDER-TO-DELIVERY DEMO
# =========================================================
# What this app does:
# 1. Takes an order from customer
# 2. Validates customer, address, duplicate order, stock, payment
# 3. Handles payment failure and out-of-stock as exceptions
# 4. Moves order to warehouse
# 5. Moves order to logistics
# 6. Closes the order
# =========================================================

import random
from datetime import datetime, timedelta

import pandas as pd
import streamlit as st


# =========================================================
# 1) CUSTOM EXCEPTIONS
# =========================================================
class OutOfStockError(Exception):
    pass


class PaymentFailedError(Exception):
    pass


# =========================================================
# 2) PAGE SETUP
# =========================================================
st.set_page_config(
    page_title="Order to Delivery Demo",
    page_icon="🛒",
    layout="wide",
)


# =========================================================
# 3) MASTER DATA
# =========================================================
PRODUCTS = {
    "Laptop": {"price": 75000, "stock": 10, "reorder_level": 3},
    "Mouse": {"price": 1200, "stock": 20, "reorder_level": 5},
    "Keyboard": {"price": 3500, "stock": 15, "reorder_level": 4},
    "Headphones": {"price": 4800, "stock": 8, "reorder_level": 2},
    "Smartphone": {"price": 50000, "stock": 12, "reorder_level": 3},
}

PARTNERS = ["BlueDart", "Delhivery", "Ekart", "Amazon Logistics"]


# =========================================================
# 4) SESSION STATE
# =========================================================
if "inventory" not in st.session_state:
    st.session_state.inventory = {p: d["stock"] for p, d in PRODUCTS.items()}

if "orders" not in st.session_state:
    st.session_state.orders = []

if "logs" not in st.session_state:
    st.session_state.logs = []

if "selected_product" not in st.session_state:
    st.session_state.selected_product = "Laptop"

if "selected_customer_order" not in st.session_state:
    st.session_state.selected_customer_order = None

if "selected_validation_order" not in st.session_state:
    st.session_state.selected_validation_order = None

if "selected_warehouse_order" not in st.session_state:
    st.session_state.selected_warehouse_order = None

if "selected_logistics_order" not in st.session_state:
    st.session_state.selected_logistics_order = None


# =========================================================
# 5) HELPER FUNCTIONS
# =========================================================
def now():
    return datetime.now()


def fmt(dt):
    return dt.strftime("%d %b %Y, %I:%M %p")


def money(value):
    return f"₹{value:,.0f}"


def new_id(prefix, low, high):
    return f"{prefix}{random.randint(low, high)}"


def new_request_id():
    return new_id("REQ", 100000, 999999)


def new_order_id():
    return new_id("ORD", 100000, 999999)


def new_tracking_id():
    return new_id("TRK", 1000000, 9999999)


def get_order(request_id):
    for order in st.session_state.orders:
        if order["request_id"] == request_id:
            return order
    return None


def add_log(order, actor, message):
    entry = {
        "time": fmt(now()),
        "actor": actor,
        "order_id": order["request_id"],
        "message": message,
    }
    st.session_state.logs.insert(0, entry)
    order["events"].append(entry)


def stock_health(product_name):
    stock = st.session_state.inventory[product_name]
    reorder_level = PRODUCTS[product_name]["reorder_level"]

    if stock == 0:
        return "Out of Stock"
    if stock <= reorder_level:
        return "Low Stock"
    return "Healthy"


def low_stock_alerts():
    alerts = []
    for product_name, data in PRODUCTS.items():
        stock = st.session_state.inventory[product_name]
        if stock <= data["reorder_level"]:
            alerts.append((product_name, stock, data["reorder_level"]))
    return alerts


def reset_app():
    st.session_state.inventory = {p: d["stock"] for p, d in PRODUCTS.items()}
    st.session_state.orders = []
    st.session_state.logs = []
    st.session_state.selected_product = "Laptop"
    st.session_state.selected_customer_order = None
    st.session_state.selected_validation_order = None
    st.session_state.selected_warehouse_order = None
    st.session_state.selected_logistics_order = None


# =========================================================
# 6) CREATE ORDER
# =========================================================
def create_order(customer, product, qty, address, payment_method, payment_result):
    created_dt = now()
    total = PRODUCTS[product]["price"] * qty

    order = {
        "request_id": new_request_id(),
        "order_id": "",
        "tracking_id": "",
        "customer": customer.strip(),
        "product": product,
        "qty": int(qty),
        "address": address.strip(),
        "payment_method": payment_method,
        "payment_result": payment_result,
        "payment_status": "Paid" if payment_result == "Success" else "Failed",
        "status": "Order Received",
        "partner": "",
        "cancel_reason": "",
        "stock_deducted": False,
        "total": total,
        "created_dt": created_dt,
        "created_at": fmt(created_dt),
        "validation": [],
        "alerts": [],
        "events": [],
    }

    add_log(order, "Customer", f"Order created for {product} x {qty}.")
    add_log(order, "Customer", f"Payment attempt: {payment_result} ({payment_method}).")

    st.session_state.orders.append(order)
    return order


# =========================================================
# 7) VALIDATION RULES
# =========================================================
def validate_basic_rules(order):
    checks = []

    # Rule 1: Customer name
    name_ok = len(order["customer"].strip()) >= 3
    checks.append(
        {
            "rule": "Customer name",
            "ok": name_ok,
            "message": "Valid name." if name_ok else "Name must be at least 3 characters.",
        }
    )

    # Rule 2: Address
    address_ok = len(order["address"].strip()) >= 10
    checks.append(
        {
            "rule": "Delivery address",
            "ok": address_ok,
            "message": "Valid address." if address_ok else "Address must be at least 10 characters.",
        }
    )

    # Rule 3: Product and quantity
    product_ok = order["product"] in PRODUCTS
    qty_ok = isinstance(order["qty"], int) and order["qty"] > 0
    checks.append(
        {
            "rule": "Product and quantity",
            "ok": product_ok and qty_ok,
            "message": "Valid product and quantity." if (product_ok and qty_ok) else "Invalid product or quantity.",
        }
    )

    # Rule 4: Duplicate order in last 10 minutes
    duplicate = False
    for existing in st.session_state.orders:
        if existing["request_id"] == order["request_id"]:
            continue

        same_customer = existing["customer"].strip().lower() == order["customer"].strip().lower()
        same_product = existing["product"] == order["product"]
        same_qty = existing["qty"] == order["qty"]
        active = existing["status"] not in ("Cancelled", "Delivered", "Order Closed")
        recent = (order["created_dt"] - existing["created_dt"]) <= timedelta(minutes=10)

        if same_customer and same_product and same_qty and active and recent:
            duplicate = True
            break

    checks.append(
        {
            "rule": "Duplicate check",
            "ok": not duplicate,
            "message": "No duplicate order found." if not duplicate else "Same customer, product, and quantity found in last 10 minutes.",
        }
    )

    return checks


def check_stock_or_raise(order, checks):
    available = st.session_state.inventory.get(order["product"], 0)

    if order["qty"] > available:
        checks.append(
            {
                "rule": "Stock availability",
                "ok": False,
                "message": f"Requested {order['qty']} units, but only {available} units are available.",
            }
        )
        raise OutOfStockError(f"Out of stock for {order['product']}. Only {available} units are available.")

    checks.append(
        {
            "rule": "Stock availability",
            "ok": True,
            "message": f"Available stock: {available}.",
        }
    )

    # Low stock warning after allocation
    remaining = available - order["qty"]
    reorder_level = PRODUCTS[order["product"]]["reorder_level"]

    if remaining == 0:
        checks.append(
            {
                "rule": "Low stock alert",
                "ok": True,
                "message": "This order will use the last unit. Reorder soon.",
            }
        )
    elif remaining <= reorder_level:
        checks.append(
            {
                "rule": "Low stock alert",
                "ok": True,
                "message": f"Remaining stock will be {remaining}, which is at or below reorder level.",
            }
        )

    return available


def check_payment_or_raise(order, checks):
    if order["payment_status"] != "Paid":
        checks.append(
            {
                "rule": "Payment",
                "ok": False,
                "message": "Payment failed. Retry required.",
            }
        )
        raise PaymentFailedError("Payment failed. Please retry payment.")

    checks.append(
        {
            "rule": "Payment",
            "ok": True,
            "message": "Payment successful.",
        }
    )


# =========================================================
# 8) PROCESS VALIDATION
# =========================================================
def process_validation(order):
    checks = validate_basic_rules(order)
    order["validation"] = checks
    order["alerts"] = [c["message"] for c in checks if c["rule"] == "Low stock alert"]

    # First handle basic validation failures
    failed_basic = [c for c in checks if c["rule"] in ("Customer name", "Delivery address", "Product and quantity", "Duplicate check") and not c["ok"]]

    if failed_basic:
        order["status"] = "Cancelled"
        order["cancel_reason"] = " | ".join(f"{c['rule']}: {c['message']}" for c in failed_basic)
        add_log(order, "Validation", f"Order cancelled. {order['cancel_reason']}")
        return

    # Then handle stock and payment using exceptions
    try:
        check_stock_or_raise(order, checks)
        check_payment_or_raise(order, checks)

        if not order["order_id"]:
            order["order_id"] = new_order_id()

        if not order["stock_deducted"]:
            st.session_state.inventory[order["product"]] -= order["qty"]
            order["stock_deducted"] = True

        order["status"] = "Order Placed"
        order["validation"] = checks
        add_log(order, "Validation", f"Order approved. Order ID: {order['order_id']}.")

    except OutOfStockError as e:
        order["status"] = "Out of Stock"
        order["cancel_reason"] = str(e)
        order["validation"] = checks
        add_log(order, "Validation", f"Out of stock. {order['cancel_reason']}")
        return

    except PaymentFailedError as e:
        order["status"] = "Payment Retry Required"
        order["cancel_reason"] = str(e)
        order["validation"] = checks
        add_log(order, "Validation", f"Payment failed. {order['cancel_reason']}")
        return

    except Exception as e:
        order["status"] = "Cancelled"
        order["cancel_reason"] = f"Unexpected error: {e}"
        order["validation"] = checks
        add_log(order, "Validation", f"Unexpected error. {order['cancel_reason']}")
        return


# =========================================================
# 9) SIMPLE DISPLAY HELPERS
# =========================================================
def show_order(order):
    if not order:
        st.info("No order selected.")
        return

    st.write(f"**Request ID:** {order['request_id']}")
    st.write(f"**Order ID:** {order['order_id'] or 'Pending'}")
    st.write(f"**Tracking ID:** {order['tracking_id'] or 'Pending'}")
    st.write(f"**Customer:** {order['customer']}")
    st.write(f"**Product:** {order['product']}")
    st.write(f"**Quantity:** {order['qty']}")
    st.write(f"**Payment:** {order['payment_status']}")
    st.write(f"**Status:** {order['status']}")
    st.write(f"**Partner:** {order['partner'] or 'Pending'}")
    st.write(f"**Total:** {money(order['total'])}")
    st.write(f"**Address:** {order['address']}")

    if order["alerts"]:
        for msg in order["alerts"]:
            st.warning(msg)

    if order["status"] in ("Cancelled", "Out of Stock", "Payment Retry Required") and order["cancel_reason"]:
        st.error(order["cancel_reason"])

    if order["validation"]:
        st.markdown("**Validation Report**")
        df = pd.DataFrame(order["validation"])
        df["ok"] = df["ok"].map(lambda x: "PASS" if x else "FAIL")
        st.dataframe(
            df.rename(columns={"rule": "Rule", "ok": "Result", "message": "Message"}),
            use_container_width=True,
            hide_index=True,
        )

    if order["events"]:
        st.markdown("**Timeline**")
        df = pd.DataFrame(order["events"])
        st.dataframe(
            df.rename(columns={"time": "Time", "actor": "Actor", "message": "Message"})[["Time", "Actor", "Message"]],
            use_container_width=True,
            hide_index=True,
        )


# =========================================================
# 10) CLEAN STYLING
# =========================================================
st.markdown(
    """
    <style>
    .hero {
        background: #111827;
        color: white;
        padding: 16px 20px;
        border-radius: 14px;
        margin-bottom: 14px;
    }
    .hero h1 {
        margin: 0;
        color: white;
        font-size: 1.6rem;
    }
    .hero p {
        margin: 4px 0 0;
        color: #d1d5db;
        font-size: 0.95rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# =========================================================
# 11) SIDEBAR
# =========================================================
with st.sidebar:
    st.title("Controls")

    if st.button("Reset App"):
        reset_app()
        st.rerun()

    st.markdown("---")
    st.subheader("Inventory")

    for product_name in PRODUCTS:
        stock = st.session_state.inventory[product_name]
        st.write(f"**{product_name}**: {stock} ({stock_health(product_name)})")

    st.markdown("---")
    st.subheader("Low Stock Alert")
    alerts = low_stock_alerts()
    if alerts:
        for name, stock, reorder_level in alerts:
            st.warning(f"{name}: {stock} left (Reorder: {reorder_level})")
    else:
        st.success("No low stock items.")


# =========================================================
# 12) HEADER
# =========================================================
st.markdown(
    """
    <div class="hero">
        <h1>Order-to-Delivery Demo</h1>
    </div>
    """,
    unsafe_allow_html=True,
)


# =========================================================
# 13) METRICS
# =========================================================
total_orders = len(st.session_state.orders)
placed_orders = len([o for o in st.session_state.orders if o["status"] == "Order Placed"])
delivered_orders = len([o for o in st.session_state.orders if o["status"] in ("Delivered", "Order Closed")])
cancelled_orders = len([o for o in st.session_state.orders if o["status"] == "Cancelled"])

m1, m2, m3, m4 = st.columns(4)
m1.metric("Total Orders", total_orders)
m2.metric("Order Placed", placed_orders)
m3.metric("Delivered", delivered_orders)
m4.metric("Cancelled", cancelled_orders)

st.markdown("### Inventory Status")
inv_data = []
for product_name, data in PRODUCTS.items():
    inv_data.append(
        {
            "Product": product_name,
            "Price": money(data["price"]),
            "Stock": st.session_state.inventory[product_name],
            "Reorder Level": data["reorder_level"],
            "Status": stock_health(product_name),
        }
    )
st.dataframe(pd.DataFrame(inv_data), use_container_width=True, hide_index=True)


# =========================================================
# 14) TABS
# =========================================================
tab_customer, tab_validation, tab_warehouse, tab_logistics, tab_log = st.tabs(
    ["🛒 Customer", "⚙️ Validation", "📦 Warehouse", "🚚 Logistics", "📝 Log"]
)


# =========================================================
# 15) CUSTOMER TAB
# =========================================================
with tab_customer:
    left, right = st.columns([1, 1], gap="large")

    with left:
        st.subheader("Products")
        product_data = []
        for product_name, data in PRODUCTS.items():
            product_data.append(
                {
                    "Product": product_name,
                    "Price": money(data["price"]),
                    "Stock": st.session_state.inventory[product_name],
                    "Status": stock_health(product_name),
                }
            )
        st.dataframe(pd.DataFrame(product_data), use_container_width=True, hide_index=True)

    with right:
        st.subheader("Place Order")

        with st.form("order_form"):
            customer_name = st.text_input("Customer Name")
            product_name = st.selectbox("Product", list(PRODUCTS.keys()), key="selected_product")
            qty = st.number_input("Quantity", min_value=1, max_value=100, step=1, value=1)
            address = st.text_area("Delivery Address")
            payment_method = st.selectbox("Payment Method", ["UPI", "Credit Card", "Cash on Delivery"])
            payment_result = st.radio("Payment Result", ["Success", "Failure"], horizontal=True)

            unit_price = PRODUCTS[product_name]["price"]
            total_amount = unit_price * int(qty)
            st.write(f"**Unit Price:** {money(unit_price)}")
            st.write(f"**Total Amount:** {money(total_amount)}")
            st.write(f"**Available Stock:** {st.session_state.inventory[product_name]}")

            submitted = st.form_submit_button("Place Order")

        if submitted:
            if len(customer_name.strip()) < 3:
                st.error("Customer name must be at least 3 characters.")
            elif len(address.strip()) < 10:
                st.error("Delivery address must be at least 10 characters.")
            else:
                order = create_order(
                    customer=customer_name,
                    product=product_name,
                    qty=int(qty),
                    address=address,
                    payment_method=payment_method,
                    payment_result=payment_result,
                )
                st.success(f"Order created: {order['request_id']}")
                st.rerun()

    st.markdown("---")
    st.subheader("Track Order")

    if not st.session_state.orders:
        st.info("No orders yet.")
    else:
        order_ids = [o["request_id"] for o in sorted(st.session_state.orders, key=lambda o: o["created_dt"])]
        selected = st.selectbox("Select Request ID", order_ids)
        st.session_state.selected_customer_order = selected
        show_order(get_order(selected))

        order = get_order(selected)
        if order and order["status"] == "Payment Retry Required":
            if st.button("Retry Payment"):
                order["payment_status"] = "Paid"
                order["payment_result"] = "Success"
                order["status"] = "Payment Retried"
                add_log(order, "Customer", "Payment retried successfully.")
                st.rerun()


# =========================================================
# 16) VALIDATION TAB
# =========================================================
with tab_validation:
    left, right = st.columns([1, 1], gap="large")

    validation_queue = sorted(
        [o for o in st.session_state.orders if o["status"] in ("Order Received", "Payment Retry Required", "Payment Retried")],
        key=lambda o: o["created_dt"],
    )

    with left:
        st.subheader("Orders Waiting")
        if not validation_queue:
            st.info("No orders waiting for validation.")
        else:
            ids = [o["request_id"] for o in validation_queue]
            selected = st.selectbox("Select Order", ids, key="validation_select_order")
            st.session_state.selected_validation_order = selected
            show_order(get_order(selected))

    with right:
        st.subheader("Run Validation")
        order = get_order(st.session_state.selected_validation_order) if st.session_state.selected_validation_order else None

        if not order:
            st.info("Select an order to validate.")
        else:
            st.write(f"**Available Stock:** {st.session_state.inventory[order['product']]}")
            st.write(f"**Requested Quantity:** {order['qty']}")

            if order["status"] in ("Order Received", "Payment Retry Required", "Payment Retried"):
                if st.button("Validate Order"):
                    process_validation(order)
                    st.rerun()

            elif order["status"] == "Order Placed":
                st.success("Order is valid and ready for warehouse.")
                if st.button("Send to Warehouse"):
                    order["status"] = "Received by Warehouse"
                    add_log(order, "Validation", "Order sent to warehouse.")
                    st.rerun()

            elif order["status"] == "Out of Stock":
                st.error("This order cannot proceed because stock is not available.")

            elif order["status"] == "Cancelled":
                st.error(order.get("cancel_reason", "Order cancelled."))

            else:
                st.info(f"Current status: {order['status']}")

    st.markdown("---")
    st.subheader("Validation Checks")
    st.write("Customer name")
    st.write("Delivery address")
    st.write("Duplicate order within 10 minutes")
    st.write("Inventory stock")
    st.write("Payment status")


# =========================================================
# 17) WAREHOUSE TAB
# =========================================================
with tab_warehouse:
    left, right = st.columns([1, 1], gap="large")

    warehouse_queue = sorted(
        [o for o in st.session_state.orders if o["status"] in ("Received by Warehouse", "Picked", "Packed", "Ready for Shipment")],
        key=lambda o: o["created_dt"],
    )

    with left:
        st.subheader("Warehouse Queue")
        if not warehouse_queue:
            st.info("No warehouse orders.")
        else:
            ids = [o["request_id"] for o in warehouse_queue]
            selected = st.selectbox("Select Order", ids, key="warehouse_select_order")
            st.session_state.selected_warehouse_order = selected
            show_order(get_order(selected))

    with right:
        st.subheader("Warehouse Actions")
        order = get_order(st.session_state.selected_warehouse_order) if st.session_state.selected_warehouse_order else None

        if not order:
            st.info("Select an order.")
        else:
            if order["status"] == "Received by Warehouse":
                if st.button("Pick Item"):
                    order["status"] = "Picked"
                    add_log(order, "Warehouse", "Item picked.")
                    st.rerun()

            elif order["status"] == "Picked":
                if st.button("Pack Item"):
                    order["status"] = "Packed"
                    add_log(order, "Warehouse", "Item packed.")
                    st.rerun()

            elif order["status"] == "Packed":
                st.write("Damage check")
                c1, c2 = st.columns(2)

                with c1:
                    if st.button("No Damage"):
                        order["status"] = "Ready for Shipment"
                        add_log(order, "Warehouse", "Damage check passed.")
                        st.rerun()

                with c2:
                    if st.button("Damaged"):
                        st.session_state.inventory[order["product"]] += order["qty"]
                        order["stock_deducted"] = False
                        order["status"] = "Cancelled"
                        order["cancel_reason"] = "Damaged item found. Stock returned."
                        add_log(order, "Warehouse", order["cancel_reason"])
                        st.rerun()

            elif order["status"] == "Ready for Shipment":
                st.success("Ready for logistics.")


# =========================================================
# 18) LOGISTICS TAB
# =========================================================
with tab_logistics:
    left, right = st.columns([1, 1], gap="large")

    logistics_queue = sorted(
        [o for o in st.session_state.orders if o["status"] in ("Ready for Shipment", "Assigned to Logistics", "Shipped", "Out for Delivery", "Delivered", "Order Closed")],
        key=lambda o: o["created_dt"],
    )

    with left:
        st.subheader("Logistics Queue")
        if not logistics_queue:
            st.info("No logistics orders.")
        else:
            ids = [o["request_id"] for o in logistics_queue]
            selected = st.selectbox("Select Order", ids, key="logistics_select_order")
            st.session_state.selected_logistics_order = selected
            show_order(get_order(selected))

    with right:
        st.subheader("Logistics Actions")
        order = get_order(st.session_state.selected_logistics_order) if st.session_state.selected_logistics_order else None

        if not order:
            st.info("Select an order.")
        else:
            if order["status"] == "Ready for Shipment":
                partner = st.selectbox("Partner", PARTNERS)
                if st.button("Assign Partner"):
                    order["partner"] = partner
                    order["tracking_id"] = new_tracking_id()
                    order["status"] = "Assigned to Logistics"
                    add_log(order, "Logistics", f"Partner assigned: {partner}.")
                    st.rerun()

            elif order["status"] == "Assigned to Logistics":
                if st.button("Ship Order"):
                    order["status"] = "Shipped"
                    add_log(order, "Logistics", "Order shipped.")
                    st.rerun()

            elif order["status"] == "Shipped":
                if st.button("Mark Out for Delivery"):
                    order["status"] = "Out for Delivery"
                    add_log(order, "Logistics", "Out for delivery.")
                    st.rerun()

            elif order["status"] == "Out for Delivery":
                if st.button("Mark Delivered"):
                    order["status"] = "Delivered"
                    add_log(order, "Logistics", "Order delivered.")
                    st.rerun()

            elif order["status"] == "Delivered":
                if st.button("Close Order"):
                    order["status"] = "Order Closed"
                    add_log(order, "System", "Order closed.")
                    st.rerun()

            else:
                st.info(f"Current status: {order['status']}")


# =========================================================
# 19) LOG TAB
# =========================================================
with tab_log:
    st.subheader("System Log")

    if not st.session_state.logs:
        st.info("No logs yet.")
    else:
        log_df = pd.DataFrame(st.session_state.logs)
        st.dataframe(
            log_df[["time", "actor", "order_id", "message"]].rename(
                columns={
                    "time": "Time",
                    "actor": "Actor",
                    "order_id": "Order ID",
                    "message": "Message",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )

    st.markdown("---")
    st.subheader("All Orders")

    if st.session_state.orders:
        rows = []
        for o in sorted(st.session_state.orders, key=lambda o: o["created_dt"]):
            rows.append(
                {
                    "Request ID": o["request_id"],
                    "Order ID": o["order_id"] or "Pending",
                    "Customer": o["customer"],
                    "Product": o["product"],
                    "Qty": o["qty"],
                    "Status": o["status"],
                    "Payment": o["payment_status"],
                    "Partner": o["partner"] or "Pending",
                    "Total": money(o["total"]),
                }
            )
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.info("No orders created yet.")