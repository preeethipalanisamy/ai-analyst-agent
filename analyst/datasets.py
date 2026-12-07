"""The kinds of files the analyst understands, how to read them and what templates look like.

Sales files reuse mapping.py. The other files (expenses, invoices, inventory) are
described here with the same idea: guess which column plays which role, let the user
correct it, then work from a standardized table with fixed column names.
"""
import io
import re
import pandas as pd
from . import mapping

_NUM = {"expenses": ["amount"], "invoices": ["amount", "paid_amount"],
        "inventory": ["on_hand", "unit_cost", "reorder_level"], "budget": ["budget"],
        "staff": ["hours", "output"], "capacity": ["booked", "capacity"]}
_DATE = {"expenses": ["date"], "invoices": ["date", "due_date"], "inventory": [], "budget": ["date"],
         "staff": ["date"], "capacity": ["date"]}

DATASETS = {
    "sales": {
        "label": "Sales records",
        "roles": mapping.ROLES, "required": mapping.REQUIRED,
        "history": "At least 3 months; 12+ months unlocks seasonality and forecasts.",
        "how": ["Export orders or bills from your billing, POS or e-commerce system (CSV or Excel).",
                "Using a notebook? Type each sale into the template: one row per item sold, with its date.",
                "Add customer, product and cost columns if you can; each one unlocks more analyses."],
        "maintain": ["Record every sale on the day it happens, with the date.",
                     "Use one spelling for each product, customer and channel.",
                     "Keep returns as negative amounts instead of deleting the original sale."],
        "template": [
            {"date": "2026-01-03", "order_id": "A101", "customer": "C001", "product": "Tea 250g", "category": "Beverages",
             "quantity": 2, "revenue": 360, "cost": 220, "channel": "Walk-in", "region": "Chennai"},
            {"date": "2026-01-03", "order_id": "A102", "customer": "C002", "product": "Biscuits", "category": "Snacks",
             "quantity": 5, "revenue": 150, "cost": 95, "channel": "WhatsApp", "region": "Chennai"},
            {"date": "2026-01-04", "order_id": "A103", "customer": "C001", "product": "Coffee 200g", "category": "Beverages",
             "quantity": 1, "revenue": 280, "cost": 170, "channel": "Walk-in", "region": "Madurai"}],
    },
    "expenses": {
        "label": "Expenses",
        "roles": {"date": "Expense date", "amount": "Amount paid", "category": "Expense type (rent, salary, ...)",
                  "vendor": "Paid to"},
        "required": ["date", "amount"],
        "syn": {"date": ["date", "expense_date", "paid_on", "payment_date", "txn_date", "transaction_date", "bill_date"],
                "amount": ["amount", "expense", "expense_amount", "cost", "total", "paid", "debit", "value"],
                "category": ["category", "expense_category", "head", "expense_head", "type", "account", "ledger"],
                "vendor": ["vendor", "supplier", "paid_to", "payee", "party", "name"]},
        "history": "At least 3 months of monthly expenses; 12 months shows seasonal patterns.",
        "how": ["Copy expenses from your notebook, bank statement or accounting software into the template.",
                "Give every entry a date, an amount and a type such as rent, salary, stock purchase or electricity.",
                "Set aside 10 minutes at the end of each week to enter that week's expenses."],
        "maintain": ["Use a short fixed list of expense types and stick to it.",
                     "Keep personal and business spending separate.",
                     "Enter the amount actually paid, with the date it was paid."],
        "template": [
            {"date": "2026-01-05", "amount": 15000, "category": "Rent", "vendor": "Landlord"},
            {"date": "2026-01-07", "amount": 4200, "category": "Electricity", "vendor": "TNEB"},
            {"date": "2026-01-10", "amount": 38000, "category": "Salaries", "vendor": "Staff"}],
    },
    "invoices": {
        "label": "Invoices and payments",
        "roles": {"date": "Invoice date", "customer": "Customer name or ID", "amount": "Invoice amount",
                  "due_date": "Due date", "paid_amount": "Amount received so far", "status": "Payment status"},
        "required": ["date", "customer", "amount"],
        "syn": {"date": ["invoice_date", "date", "bill_date", "issued_on", "invoice_dt"],
                "customer": ["customer", "customer_name", "client", "party", "party_name", "buyer", "customer_id"],
                "amount": ["amount", "invoice_amount", "total", "invoice_total", "bill_amount", "net_amount", "value"],
                "due_date": ["due_date", "due", "payment_due", "due_on", "pay_by"],
                "paid_amount": ["paid_amount", "amount_paid", "paid", "received", "received_amount", "payment_received"],
                "status": ["status", "payment_status", "paid_status", "state"]},
        "history": "All invoices that are still unpaid, plus the last 3 to 6 months of paid ones.",
        "how": ["List every credit sale: who, how much, invoice date and due date.",
                "Each time a payment arrives, update the amount received or mark the invoice as paid.",
                "Accounting software such as Tally or Zoho Books can export this as an invoices or outstanding report."],
        "maintain": ["Always write a due date on credit sales (for example 30 days).",
                     "Update payments the same week they arrive.",
                     "Use the same customer name every time."],
        "template": [
            {"date": "2026-01-02", "customer": "Sri Traders", "amount": 25000, "due_date": "2026-02-01",
             "paid_amount": 25000, "status": "Paid"},
            {"date": "2026-01-10", "customer": "Kumar Stores", "amount": 18000, "due_date": "2026-02-09",
             "paid_amount": 0, "status": "Unpaid"},
            {"date": "2026-01-15", "customer": "Sri Traders", "amount": 12000, "due_date": "2026-02-14",
             "paid_amount": 5000, "status": "Partial"}],
    },
    "inventory": {
        "label": "Current stock",
        "roles": {"product": "Product name", "on_hand": "Quantity in stock now", "unit_cost": "Cost per unit",
                  "reorder_level": "Reorder level (optional)"},
        "required": ["product", "on_hand"],
        "syn": {"product": ["product", "product_name", "item", "item_name", "sku", "product_id", "name"],
                "on_hand": ["on_hand", "stock", "quantity", "qty", "current_stock", "closing_stock", "in_stock", "available", "balance"],
                "unit_cost": ["unit_cost", "cost", "cost_price", "purchase_price", "buying_price", "rate"],
                "reorder_level": ["reorder_level", "reorder_point", "min_stock", "minimum_stock", "min_qty"]},
        "history": "A snapshot of today's stock. Repeat it every month for trends.",
        "how": ["Count what is on the shelf and list each product with its quantity.",
                "Add the cost per unit so we can show how much money is tied up in slow stock.",
                "Use exactly the same product names as in your sales file so the two can be matched."],
        "maintain": ["Do a stock count at least once a month.",
                     "Name each product the same way in sales, purchases and stock.",
                     "Set a reorder level for fast-moving items."],
        "template": [
            {"product": "Tea 250g", "on_hand": 40, "unit_cost": 110, "reorder_level": 20},
            {"product": "Biscuits", "on_hand": 120, "unit_cost": 19, "reorder_level": 50},
            {"product": "Coffee 200g", "on_hand": 6, "unit_cost": 170, "reorder_level": 15}],
    },
    "budget": {
        "label": "Budget",
        "roles": {"category": "Expense type (same names as in your expenses)", "budget": "Budgeted amount (per month)",
                  "date": "Month (optional)"},
        "required": ["category", "budget"],
        "syn": {"category": ["category", "expense_category", "head", "expense_head", "type", "account", "ledger", "item"],
                "budget": ["budget", "budget_amount", "planned", "planned_amount", "target", "allocated", "limit"],
                "date": ["month", "date", "period", "budget_month"]},
        "history": "One planned amount per expense type, per month if it changes.",
        "how": ["List each expense type and how much you plan to spend on it each month.",
                "Use exactly the same expense type names you use when recording expenses.",
                "Review the plan every quarter and update it."],
        "maintain": ["Keep the same list of expense types in both your budget and your expenses.",
                     "Set the budget before the month starts, not after."],
        "template": [
            {"category": "Rent", "budget": 15000, "date": "2026-01-01"},
            {"category": "Salaries", "budget": 40000, "date": "2026-01-01"},
            {"category": "Electricity", "budget": 4000, "date": "2026-01-01"}],
    },
    "staff": {
        "label": "Staff hours and output",
        "roles": {"employee": "Employee name or ID", "hours": "Hours worked", "output": "Output (sales, jobs or items handled)",
                  "date": "Date (optional)"},
        "required": ["employee", "hours"],
        "syn": {"employee": ["employee", "employee_name", "staff", "staff_name", "name", "worker", "employee_id", "person"],
                "hours": ["hours", "hours_worked", "work_hours", "duration", "time_worked", "shift_hours"],
                "output": ["output", "sales", "revenue", "jobs", "tasks", "units", "orders_handled", "sales_amount", "billed"],
                "date": ["date", "work_date", "shift_date", "day"]},
        "history": "At least 4 weeks of shifts to compare people fairly.",
        "how": ["Note each person's hours per day from your attendance register or shift sheet.",
                "Add what each person produced that day: sales made, jobs finished or customers served.",
                "Enter it weekly from your attendance book into the template."],
        "maintain": ["Record hours and output for every shift, not only the busy ones.",
                     "Use the same name or ID for each person every time."],
        "template": [
            {"date": "2026-01-05", "employee": "Asha", "hours": 8, "output": 12500},
            {"date": "2026-01-05", "employee": "Ravi", "hours": 8, "output": 9800},
            {"date": "2026-01-06", "employee": "Asha", "hours": 6, "output": 8400}],
    },
    "capacity": {
        "label": "Bookings and capacity",
        "roles": {"date": "Date", "booked": "Slots, rooms or seats used", "capacity": "Slots, rooms or seats available",
                  "resource": "Room, chair or class name (optional)"},
        "required": ["date", "booked", "capacity"],
        "syn": {"date": ["date", "day", "booking_date", "stay_date", "appointment_date"],
                "booked": ["booked", "used", "occupied", "appointments", "bookings", "seats_filled", "rooms_sold", "attended"],
                "capacity": ["capacity", "available", "total_slots", "slots", "rooms", "seats", "total_rooms"],
                "resource": ["resource", "room", "chair", "class", "branch", "service"]},
        "history": "At least 8 weeks, one row per day (or per day and room).",
        "how": ["Each day, count how many slots, rooms or seats you could have sold, and how many you did.",
                "Use your appointment book, booking sheet or reservation system for the numbers.",
                "If you have several rooms or chairs, add one row for each."],
        "maintain": ["Record capacity even on quiet days so the average is honest.",
                     "Count a slot as used only if it was actually served."],
        "template": [
            {"date": "2026-01-05", "booked": 14, "capacity": 20, "resource": "Chair 1"},
            {"date": "2026-01-06", "booked": 19, "capacity": 20, "resource": "Chair 1"},
            {"date": "2026-01-07", "booked": 8, "capacity": 20, "resource": "Chair 1"}],
    },
}


def label(ds):
    return DATASETS[ds]["label"]


def template_bytes(ds):
    return pd.DataFrame(DATASETS[ds]["template"]).to_csv(index=False).encode("utf-8")


def load(name, content):
    """Read an uploaded CSV or Excel file into a DataFrame."""
    buf = io.BytesIO(content)
    if name.lower().endswith(("xlsx", "xls")):
        df = pd.read_excel(buf)
    else:
        try:
            df = pd.read_csv(buf)
        except UnicodeDecodeError:
            df = pd.read_csv(io.BytesIO(content), encoding="latin-1")
    df = df.dropna(how="all")
    df.columns = [str(c).strip() for c in df.columns]
    junk = [c for c in df.columns if (c == "" or c.lower().startswith("unnamed")) and df[c].isna().all()]
    df = df.drop(columns=junk)
    if df.empty:
        raise ValueError("the file has no rows")
    return df


_norm = mapping._norm


def guess(ds, df):
    if ds == "sales":
        return mapping.guess_mapping(df)
    syn, cols = DATASETS[ds]["syn"], {c: _norm(c) for c in df.columns}
    found, used = {r: None for r in DATASETS[ds]["roles"]}, set()
    for role, words in syn.items():                       # exact name match
        for c, n in cols.items():
            if c not in used and n in words:
                found[role] = c
                used.add(c)
                break
    for role, words in syn.items():                       # name contains a keyword
        if found[role]:
            continue
        for c, n in cols.items():
            if c not in used and any(len(w) >= 4 and w in n for w in words):
                found[role] = c
                used.add(c)
                break
    return found


def standardize(ds, df, m):
    if ds == "sales":
        return mapping.standardize(df, m)
    out = pd.DataFrame(index=df.index)
    for role, col in m.items():
        if not col or col not in df.columns:
            continue
        s = df[col]
        if role in _DATE[ds]:
            out[role] = pd.to_datetime(s, errors="coerce", format="mixed")
        elif role in _NUM[ds]:
            out[role] = mapping._to_number(s)
        else:
            out[role] = s.astype("string").str.strip()
    return out
