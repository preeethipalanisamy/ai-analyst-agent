"""Column mapping: figure out which column plays which business role.

An uploaded file can call its columns anything ("Sale Amount", "cust_id").
We guess the role of each column from its name, let the user correct it,
and then build a standardized table with fixed names (date, revenue, ...).
Every analysis only ever sees the standardized table.
"""
import re
import pandas as pd

ROLES = {
    "date": "Order / transaction date",
    "revenue": "Revenue (sales amount on that row)",
    "order_id": "Order ID (one ID per order)",
    "customer": "Customer ID or name",
    "product": "Product name",
    "category": "Product category",
    "channel": "Sales / marketing channel",
    "region": "Region / city / state",
    "cost": "Cost (total cost of the items on that row)",
    "quantity": "Quantity sold",
    "unit_price": "Price per unit (used if there is no revenue column)",
    "profit": "Profit on that row (used to work out cost if there is no cost column)",
}
REQUIRED = ["date", "revenue"]

SYNONYMS = {
    "date": ["order_date", "bill_date", "invoice_date", "date", "transaction_date", "payment_date", "visit_date", "booking_date",
             "sale_date", "purchase_date", "created_at", "timestamp", "order_datetime"],
    "revenue": ["revenue", "sales_amount", "sales_value", "sale_amount", "net_sales", "total_sales", "total_amount", "total_spent",
                "order_value", "invoice_value", "invoice_amount", "bill_amount", "billed_amount", "line_total", "fee_charged", "fee_paid",
                "amount_paid", "gmv", "turnover", "fees", "fee", "income", "charges", "sales", "amount", "total", "value"],
    "order_id": ["order_id", "order_no", "order_number", "invoice_no", "invoice_id", "invoice_number", "bill_no", "bill_number", "receipt_no",
                 "receipt_number", "txn_id", "transaction_id", "booking_id", "lot_no", "sale_id", "ref_no", "invoice", "receipt"],
    "customer": ["customer_id", "customer", "customer_name", "cust_id", "cust", "client_id", "client_name", "client", "patient_id", "student_id",
                 "guest_id", "member_id", "buyer_id", "user_id", "party_name", "party", "patient", "student", "guest", "member", "buyer"],
    "product": ["product", "product_name", "item_name", "item", "menu_item", "product_code", "product_description", "description", "particulars",
                "service", "treatment", "course", "room_type", "crop", "project", "plan", "sku", "product_id"],
    "category": ["category", "product_category", "item_category", "service_type", "plan_type", "treatment_type", "work_type", "crop_type",
                 "product_line", "product_group", "item_group", "department", "product_type", "sub_category", "group", "program", "package", "segment"],
    "channel": ["channel", "sales_channel", "marketing_channel", "order_type", "order_source", "order_mode", "sales_mode", "signup_channel",
                "booking_channel", "lead_source", "referral_source", "referred_by", "acquisition_channel", "traffic_source", "source", "medium", "market"],
    "region": ["region", "branch", "branch_name", "outlet", "store_name", "store", "shop", "centre", "center", "property", "site", "district",
               "territory", "location", "city", "state", "area", "zone", "country"],
    "cost": ["cost", "total_cost", "production_cost", "direct_cost", "purchase_cost", "food_cost", "consumables_cost", "delivery_cost",
             "cost_to_serve", "cogs", "cost_of_goods_sold", "expense"],
    "quantity": ["quantity", "quantity_sold", "quantity_kg", "qty", "units_sold", "units", "sessions", "seats", "nights", "months", "hours", "volume", "nos"],
    "unit_price": ["unit_price", "price_per_unit", "selling_price", "price"],
    "profit": ["profit", "gross_profit", "net_profit"],
}
# Common words that are only accepted when they are the WHOLE column name (so "Sales Mode" is not mistaken for revenue).
WEAK = {"sales", "total", "amount", "value", "invoice", "receipt", "fee", "fees", "hours", "months", "seats", "units", "plan", "service",
        "course", "project", "crop", "group", "package", "program", "store", "shop", "state", "city", "area", "zone", "market", "source",
        "description", "item", "particulars", "medium", "income", "charges", "price", "member", "guest", "student", "patient", "buyer",
        "party", "client", "treatment", "country", "location", "site", "centre", "center", "property", "district", "territory",
        "segment", "department", "sessions", "nights", "volume", "nos", "expense"}


def _norm(name):
    name = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", str(name))          # InvoiceNo -> Invoice_No
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def _has(name, syn):
    """True if the words of `syn` appear together, as whole words, inside the column name."""
    a, b = name.split("_"), syn.split("_")
    return any(a[i:i + len(b)] == b for i in range(len(a) - len(b) + 1))


def guess_mapping(df):
    cols = {c: _norm(c) for c in df.columns}
    mapping, used = {r: None for r in ROLES}, set()
    for role, syns in SYNONYMS.items():            # pass 1: exact name match, best synonym first
        for syn in syns:
            hit = next((c for c, n in cols.items() if c not in used and n == syn), None)
            if hit:
                mapping[role] = hit
                used.add(hit)
                break
    for role, syns in SYNONYMS.items():            # pass 2: name contains a keyword
        if mapping[role]:
            continue
        for c, n in cols.items():
            if c not in used and any(s not in WEAK and _has(n, s) for s in syns):
                mapping[role], _ = c, used.add(c)
                break
    if not mapping["date"]:                        # fallback: first datetime-like column
        for c in df.columns:
            if c not in used and pd.api.types.is_datetime64_any_dtype(df[c]):
                mapping["date"] = c
                break
    return mapping


def _to_number(s):
    if pd.api.types.is_numeric_dtype(s):
        return s
    return pd.to_numeric(s.astype("string").str.replace(r"[^\d.\-]", "", regex=True), errors="coerce")


def standardize(df, mapping):
    """Return a table with canonical column names for the mapped roles only."""
    out = pd.DataFrame(index=df.index)
    for role, col in mapping.items():
        if not col or col not in df.columns:
            continue
        s = df[col]
        if role == "date":
            d = pd.to_datetime(s, errors="coerce", format="mixed")
            future = d > pd.Timestamp.today().normalize() + pd.Timedelta(days=1)
            if future.any():                              # typing mistakes such as year 2035: ignore these dates, but report them
                out.attrs["future"] = (int(future.sum()), str(s[future].iloc[0]), future)
                d = d.mask(future)
            out[role] = d
        elif role in ("revenue", "cost", "quantity", "unit_price", "profit"):
            out[role] = _to_number(s)
        else:
            out[role] = s.astype("string").str.strip()
    if "revenue" not in out.columns and {"quantity", "unit_price"} <= set(out.columns):
        out["revenue"] = out["quantity"] * out["unit_price"]            # no revenue column: quantity x unit price
    if "cost" not in out.columns and {"revenue", "profit"} <= set(out.columns):
        out["cost"] = out["revenue"] - out["profit"]                    # no cost column: revenue minus profit
    return out.drop(columns=[c for c in ("unit_price", "profit") if c in out.columns])
