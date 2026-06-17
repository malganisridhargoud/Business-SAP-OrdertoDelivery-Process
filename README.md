# Order-to-Delivery Demo (Streamlit)

A small **interactive Order-to-Delivery** demo built with **Streamlit**. It simulates a retail flow with validation, warehouse handling, logistics assignment, and a full event timeline.

---

## Features

- **Customer order intake** (name, address, product, quantity, payment simulation)
- **Validation engine**
  - Customer name length
  - Address length
  - Product + quantity checks
  - Duplicate order detection (same customer/product/qty within last 10 minutes)
- **Stock allocation & exceptions**
  - Cancels order if out of stock
  - Emits **low stock alerts** based on reorder level
- **Payment failure handling**
  - Marks order as *Payment Retry Required*
  - Allows manual retry from the Customer tab
- **Warehouse workflow**
  - Pick → Pack → Damage check → Ready for Shipment
  - Damage can return stock and cancel the order
- **Logistics workflow**
  - Assign partner + tracking ID
  - Ship → Out for delivery → Delivered → Close
- **System log + order timeline**

---

## Tech Stack

- Python
- Streamlit
- Pandas

---

## Quick Start

### 1) Install dependencies

```bash
pip install streamlit pandas
```

### 2) Run the app

```bash
streamlit run app.py
```

### 3) Use the UI

- **🛒 Customer**: place orders + retry payment failures
- **⚙️ Validation**: validate or send orders to warehouse
- **📦 Warehouse**: pick/pack and run damage checks
- **🚚 Logistics**: assign partner, ship, and deliver
- **📝 Log**: view system log and all orders

> Note: Inventory and orders are stored in `st.session_state`, so they reset on refresh unless you keep the session.

---

## Project Structure

- `app.py` — the entire Streamlit app (UI, validation logic, workflow steps, and styling)

---

## How Validation Works (High Level)

1. **Basic rules** (name/address/product/qty/duplicate check)
   - If any fail, the order is immediately **Cancelled**.
2. **Stock check**
   - If requested quantity exceeds available stock → **Out of Stock** (Cancelled for this flow).
3. **Payment check**
   - If payment result is failure → **Payment Retry Required**.
4. If all checks pass → inventory is deducted and the order becomes **Order Placed**.

---

## Styling

The app includes inline CSS for a dark **hero header** and relies on Streamlit components for the rest of the UI.

---

## Notes / Limitations

- This is a demo/simulation: there is no database or external payment/logistics integration.
- IDs (request/order/tracking) are randomly generated.

---

