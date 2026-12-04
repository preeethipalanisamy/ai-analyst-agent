"""New analyses that need more than the sales file (expenses, invoices, stock).

Each function takes `data`, a dict of standardized tables such as
{"sales": df, "expenses": df}, and returns the same result dict as analyses.py:
title, table, chart, facts  (plus optional notes and extra_tables).
"""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from .analyses import _res, BLUE, RED, GREY


def _month(df, date_col, val_col):
    return df.dropna(subset=[date_col, val_col]).set_index(date_col)[val_col].resample("MS").sum()


def expense_breakdown(data):
    d = data["expenses"].dropna(subset=["amount"]).copy()
    d["category"] = d["category"].fillna("Uncategorised") if "category" in d.columns else "All expenses"
    total = d["amount"].sum()
    by = d.groupby("category")["amount"].sum().sort_values(ascending=False)
    table = pd.DataFrame({"Category": by.index, "Amount": by.values.round(0), "Share %": (by.values / total * 100).round(1)})
    facts = [f"Total expenses recorded: {total:,.0f}.",
             f"The biggest category is {by.index[0]}, at {by.iloc[0] / total:.0%} of all spending."]
    if len(by) >= 3:
        facts.append(f"The top 3 categories make up {by.iloc[:3].sum() / total:.0%} of spending.")
    notes = []
    if "date" in d.columns and d["date"].notna().any():
        m = _month(d, "date", "amount")
        if len(m) >= 2:
            last, prev = m.iloc[-1], m.iloc[-2]
            if prev > 0:
                facts.append(f"Latest month ({m.index[-1]:%b %Y}) spending was {last:,.0f}, {last / prev - 1:+.0%} vs the month before.")
        if len(m) >= 6:
            a, b = m.iloc[-3:].sum(), m.iloc[-6:-3].sum()
            if b > 0:
                facts.append(f"The last 3 months cost {a:,.0f}, {a / b - 1:+.0%} vs the 3 months before.")
        notes.append("The most recent month may be incomplete, so compare it carefully.")
    chart = px.bar(table.head(10).iloc[::-1], x="Amount", y="Category", orientation="h")
    chart.update_traces(marker_color=BLUE)
    res = _res("Where your money is going", table, chart, facts)
    res["notes"] = notes
    return res


def profit_overview(data):
    s = data["sales"].dropna(subset=["date", "revenue"])
    e = data["expenses"].dropna(subset=["date", "amount"])
    ms, me = _month(s, "date", "revenue"), _month(e, "date", "amount")
    lo, hi = max(ms.index.min(), me.index.min()), min(ms.index.max(), me.index.max())
    if lo > hi:
        return _res("Revenue vs expenses", None, None,
                    ["Your sales and expense files cover different periods, so they cannot be compared."])
    idx = pd.date_range(lo, hi, freq="MS")
    t = pd.DataFrame({"Revenue": ms.reindex(idx).fillna(0), "Expenses": me.reindex(idx).fillna(0)})
    has_cost = "cost" in s.columns and s["cost"].notna().mean() > 0.5
    notes = ["Expenses are taken from your expense file. If it already includes stock purchases, do not also use the cost column."]
    if has_cost:
        t["Product cost"] = _month(s, "date", "cost").reindex(idx).fillna(0)
        notes.append("Product cost from your sales file is subtracted as well as expenses.")
    t["Profit"] = t["Revenue"] - t["Expenses"] - (t["Product cost"] if has_cost else 0)
    t["Margin %"] = (t["Profit"] / t["Revenue"].where(t["Revenue"] > 0) * 100).round(1)
    t.insert(0, "Month", [f"{x:%b %Y}" for x in idx])
    tot_r, tot_p = t["Revenue"].sum(), t["Profit"].sum()
    facts = [f"Across {len(idx)} month(s): revenue {tot_r:,.0f}, expenses {t['Expenses'].sum():,.0f}, profit {tot_p:,.0f}.",
             f"Overall profit margin is {tot_p / tot_r:.1%}." if tot_r > 0 else "Revenue is zero in this period.",
             f"{int((t['Profit'] < 0).sum())} of {len(idx)} months made a loss.",
             f"Best month: {t.loc[t['Profit'].idxmax(), 'Month']} ({t['Profit'].max():,.0f}). "
             f"Weakest month: {t.loc[t['Profit'].idxmin(), 'Month']} ({t['Profit'].min():,.0f})."]
    fig = go.Figure()
    fig.add_bar(x=t["Month"], y=t["Revenue"], name="Revenue", marker_color=BLUE)
    fig.add_bar(x=t["Month"], y=t["Expenses"], name="Expenses", marker_color=RED)
    fig.add_scatter(x=t["Month"], y=t["Profit"], name="Profit", mode="lines+markers", line=dict(color=GREY, width=3))
    fig.update_layout(barmode="group")
    res = _res("Revenue vs expenses by month", t.round(0), fig, facts)
    res["notes"] = notes
    return res


def receivables_aging(data):
    d = data["invoices"].dropna(subset=["amount"]).copy()
    notes = []
    if "paid_amount" in d.columns and d["paid_amount"].notna().any():
        d["open"] = (d["amount"] - d["paid_amount"].fillna(0)).clip(lower=0)
    elif "status" in d.columns:
        st_ = d["status"].str.lower().fillna("")
        paid = st_.str.contains(r"paid|settled|received|cleared", regex=True) & ~st_.str.contains(r"unpaid|not paid|partial|pending|overdue", regex=True)
        d["open"] = d["amount"].where(~paid, 0)
    else:
        d["open"] = d["amount"]
        notes.append("No paid-amount or status column was found, so every invoice is treated as unpaid.")
    open_ = d[d["open"] > 0].copy()
    if open_.empty:
        return _res("Money owed to you", None, None, ["No unpaid invoices were found. Nothing is outstanding."])
    today = pd.Timestamp.today().normalize()
    if "due_date" in open_.columns and open_["due_date"].notna().any():
        due = open_["due_date"].fillna(open_["date"] + pd.Timedelta(days=30))
    else:
        due = open_["date"] + pd.Timedelta(days=30)
        notes.append("No due date column was found, so due date is assumed to be 30 days after the invoice date.")
    open_["late"] = (today - due).dt.days
    labels = ["Not yet due", "1-30 days late", "31-60 days late", "61-90 days late", "90+ days late"]
    open_["Bucket"] = pd.cut(open_["late"], bins=[-10**6, 0, 30, 60, 90, 10**6], labels=labels)
    g = open_.groupby("Bucket", observed=False)["open"].agg(["sum", "count"]).reindex(labels).fillna(0)
    total = g["sum"].sum()
    table = pd.DataFrame({"Status": labels, "Amount": g["sum"].round(0).values, "Invoices": g["count"].astype(int).values,
                          "Share %": (g["sum"].values / total * 100).round(1)})
    overdue = total - g.loc["Not yet due", "sum"]
    facts = [f"{total:,.0f} is still unpaid across {int(g['count'].sum())} invoice(s).",
             f"{overdue:,.0f} ({overdue / total:.0%}) is already past its due date.",
             f"{g.loc['90+ days late', 'sum']:,.0f} is more than 90 days late."]
    by_c = open_.groupby("customer")["open"].sum().sort_values(ascending=False) if "customer" in open_.columns else None
    extra = []
    if by_c is not None and len(by_c):
        facts.append(f"The largest unpaid balance is {by_c.index[0]} with {by_c.iloc[0]:,.0f} ({by_c.iloc[0] / total:.0%} of the total).")
        extra.append(("Customers with the largest unpaid balances",
                      pd.DataFrame({"Customer": by_c.index[:10], "Unpaid": by_c.values[:10].round(0)})))
    chart = px.bar(table, x="Status", y="Amount")
    chart.update_traces(marker_color=[BLUE, "#C9962B", "#C9962B", RED, RED])
    res = _res("Money owed to you, by how late it is", table, chart, facts)
    res["notes"], res["extra_tables"] = notes, extra
    return res


def stock_cover(data):
    inv, s = data["inventory"].dropna(subset=["product", "on_hand"]).copy(), data["sales"].dropna(subset=["date"]).copy()
    if "product" not in s.columns:
        return _res("Stock cover", None, None, ["Your sales file needs a product column to compare with stock."])
    key = lambda x: x.astype("string").str.strip().str.lower()
    inv["k"], s["k"] = key(inv["product"]), key(s["product"])
    end, window = s["date"].max(), 90
    span = max(1, min(window, (end - s["date"].min()).days + 1))
    recent = s[s["date"] > end - pd.Timedelta(days=window)]
    units = recent.groupby("k")["quantity"].sum() if "quantity" in s.columns and s["quantity"].notna().mean() > 0.5 else recent.groupby("k").size()
    agg = {"product": ("product", "first"), "on_hand": ("on_hand", "sum")}
    if "unit_cost" in inv.columns:
        agg["unit_cost"] = ("unit_cost", "mean")
    if "reorder_level" in inv.columns:
        agg["reorder_level"] = ("reorder_level", "max")
    t = inv.groupby("k").agg(**agg).reset_index()
    ever = set(s["k"].dropna())
    t["per_day"] = t["k"].map(units / span).fillna(0)
    t["cover"] = t["on_hand"] / t["per_day"].where(t["per_day"] > 0)

    def status(r):
        if r["k"] not in ever:
            return "Not found in sales"
        if r["per_day"] == 0:
            return "No sales in 90 days"
        if r["cover"] < 14 or ("reorder_level" in r and pd.notna(r["reorder_level"]) and r["on_hand"] <= r["reorder_level"]):
            return "Reorder now"
        if r["cover"] < 30:
            return "Reorder soon"
        return "Overstocked" if r["cover"] > 120 else "Healthy"
    t["Status"] = t.apply(status, axis=1)
    order = ["Reorder now", "Reorder soon", "Healthy", "Overstocked", "No sales in 90 days", "Not found in sales"]
    counts = t["Status"].value_counts().reindex(order).fillna(0).astype(int)
    shown = t.assign(rank=t["Status"].map({o: i for i, o in enumerate(order)})).sort_values(["rank", "cover"]).head(15)
    table = pd.DataFrame({"Product": shown["product"], "In stock": shown["on_hand"].round(0), "Sold per day": shown["per_day"].round(2),
                          "Days of cover": shown["cover"].round(0), "Status": shown["Status"]})
    facts = [f"{counts['Reorder now']} item(s) need reordering now and {counts['Reorder soon']} soon.",
             f"{counts['No sales in 90 days']} item(s) had no sales in the last 90 days; {counts['Overstocked']} are overstocked (more than 120 days of cover)."]
    notes = ["Sales speed uses the last 90 days of your sales file."]
    if "unit_cost" in t.columns:
        stuck = t.loc[t["Status"].isin(["No sales in 90 days", "Overstocked"]), :]
        value = (stuck["on_hand"] * stuck["unit_cost"]).sum()
        facts.append(f"About {value:,.0f} of cash is tied up in overstocked or non-moving items.")
    matched = t["k"].isin(ever).mean()
    if matched < 0.5:
        notes.append(f"Only {matched:.0%} of your stock items were found in the sales file. Check that product names match exactly.")
    urgent = shown.loc[shown["Status"] == "Reorder now", "product"].head(3).tolist()
    if urgent:
        facts.append("Most urgent: " + ", ".join(urgent) + ".")
    chart = px.bar(x=counts.index, y=counts.values, labels={"x": "Status", "y": "Items"})
    chart.update_traces(marker_color=[RED, "#C9962B", BLUE, "#C9962B", GREY, GREY])
    res = _res("Stock health", table, chart, facts)
    res["notes"] = notes
    return res


REGISTRY = {f.__name__: f for f in [expense_breakdown, profit_overview, receivables_aging, stock_cover]}


def run(fn_name, data):
    return REGISTRY[fn_name](data)
