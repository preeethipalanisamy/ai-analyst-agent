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


def vendor_spend(data):
    d = data["expenses"].dropna(subset=["amount", "vendor"]).copy()
    total = d["amount"].sum()
    by = d.groupby("vendor")["amount"].agg(["sum", "count"]).sort_values("sum", ascending=False)
    top = by.head(15)
    table = pd.DataFrame({"Vendor": top.index, "Paid": top["sum"].round(0).values, "Payments": top["count"].astype(int).values,
                          "Share %": (top["sum"].values / total * 100).round(1)})
    facts = [f"{len(by)} vendor(s) were paid {total:,.0f} in total.",
             f"The largest vendor, {by.index[0]}, accounts for {by['sum'].iloc[0] / total:.0%} of spending."]
    if len(by) >= 3:
        facts.append(f"The top 3 vendors take {by['sum'].iloc[:3].sum() / total:.0%} of spending, so you depend on them heavily.")
    if "date" in d.columns and d["date"].notna().any():
        dd = d.dropna(subset=["date"])
        end = dd["date"].max()
        a = dd[dd["date"] > end - pd.DateOffset(months=3)].groupby("vendor")["amount"].sum()
        b = dd[(dd["date"] <= end - pd.DateOffset(months=3)) & (dd["date"] > end - pd.DateOffset(months=6))].groupby("vendor")["amount"].sum()
        delta = (a - b).dropna().sort_values(ascending=False)
        if len(delta) and delta.iloc[0] > 0:
            facts.append(f"Biggest increase: {delta.index[0]}, up {delta.iloc[0]:,.0f} compared with the 3 months before.")
    chart = px.bar(table.head(10).iloc[::-1], x="Paid", y="Vendor", orientation="h")
    chart.update_traces(marker_color=BLUE)
    res = _res("Who you pay the most", table, chart, facts)
    res["notes"] = ["Vendors are matched by exact name, so spell each one the same way every time."]
    return res


def budget_vs_actual(data):
    e = data["expenses"].dropna(subset=["amount"]).copy()
    b = data["budget"].dropna(subset=["budget", "category"]).copy()
    for t in (e, b):
        t["category"] = t["category"].astype("string").str.strip().str.lower()
    notes = []
    if "date" in b.columns and b["date"].notna().any() and "date" in e.columns:
        e["m"], b["m"] = e["date"].dt.to_period("M"), b["date"].dt.to_period("M")
        months = sorted(set(e["m"].dropna()) & set(b["m"].dropna()))
        if not months:
            return _res("Budget vs actual", None, None, ["Your budget and expenses cover different months, so they cannot be compared."])
        e, b = e[e["m"].isin(months)], b[b["m"].isin(months)]
        notes.append(f"Compared over the {len(months)} month(s) that appear in both files.")
    else:
        n = e["date"].dt.to_period("M").nunique() if "date" in e.columns and e["date"].notna().any() else 1
        b = b.groupby("category", as_index=False)["budget"].sum()
        b["budget"] = b["budget"] * max(n, 1)
        notes.append(f"Budget is treated as a monthly amount and multiplied by the {max(n, 1)} month(s) in your expenses.")
    t = pd.DataFrame({"Budget": b.groupby("category")["budget"].sum(), "Actual": e.groupby("category")["amount"].sum()}).fillna(0)
    t["Difference"] = t["Actual"] - t["Budget"]
    t["Over / under %"] = (t["Difference"] / t["Budget"].where(t["Budget"] > 0) * 100).round(1)
    t.index.name = "Category"
    t = t.sort_values("Difference", ascending=False).reset_index()
    t["Category"] = t["Category"].astype(str).str.title()
    over = t[t["Difference"] > 0]
    facts = [f"You budgeted {t['Budget'].sum():,.0f} and spent {t['Actual'].sum():,.0f} ({t['Difference'].sum():+,.0f}).",
             f"{len(over)} of {len(t)} categories are over budget."]
    if len(over):
        facts.append(f"The biggest overspend is {over.iloc[0]['Category']}, {over.iloc[0]['Difference']:,.0f} above its budget.")
    under = t[t["Difference"] < 0]
    if len(under):
        facts.append(f"The most under budget is {under.iloc[-1]['Category']}, {-under.iloc[-1]['Difference']:,.0f} below plan.")
    nobud = t[(t["Budget"] == 0) & (t["Actual"] > 0)]
    if len(nobud):
        facts.append(f"{len(nobud)} categor{'y has' if len(nobud) == 1 else 'ies have'} spending but no budget.")
    fig = go.Figure()
    fig.add_bar(x=t["Category"], y=t["Budget"], name="Budget", marker_color=BLUE)
    fig.add_bar(x=t["Category"], y=t["Actual"], name="Actual", marker_color=RED)
    fig.update_layout(barmode="group")
    res = _res("Budget vs actual spending", t.round(0), fig, facts)
    res["notes"] = notes + ["Categories are matched by name. Differences in spelling will show as separate lines."]
    return res


def staff_productivity(data):
    d = data["staff"].dropna(subset=["employee", "hours"]).copy()
    has_out = "output" in d.columns and d["output"].notna().any()
    agg = {"Hours": ("hours", "sum")}
    if has_out:
        agg["Output"] = ("output", "sum")
    t = d.groupby("employee").agg(**agg)
    notes = ["Output per hour is only a fair comparison when people do similar kinds of work."]
    facts = [f"{len(t)} people logged {t['Hours'].sum():,.0f} hours (about {t['Hours'].mean():,.0f} hours each)."]
    if has_out:
        t["Output per hour"] = (t["Output"] / t["Hours"].where(t["Hours"] > 0)).round(2)
        t = t.sort_values("Output per hour", ascending=False)
        if len(t) >= 2:
            hi, lo = t.iloc[0], t.iloc[-1]
            facts.append(f"{t.index[0]} produces the most per hour ({hi['Output per hour']:,.2f}); {t.index[-1]} the least ({lo['Output per hour']:,.2f}).")
            top_share = t["Output"].sort_values(ascending=False).iloc[:max(1, round(len(t) * 0.2))].sum() / t["Output"].sum()
            facts.append(f"The top 20% of people deliver {top_share:.0%} of total output.")
        metric = "Output per hour"
    else:
        t = t.sort_values("Hours", ascending=False)
        notes.append("No output column was found, so only hours are compared. Add sales or jobs per person for productivity.")
        metric = "Hours"
    t.index.name = "Employee"
    t = t.reset_index()
    chart = px.bar(t.head(15), x="Employee", y=metric)
    chart.update_traces(marker_color=BLUE)
    res = _res("Team hours and productivity", t.round(2), chart, facts)
    res["notes"] = notes
    return res


def capacity_utilization(data):
    d = data["capacity"].dropna(subset=["date", "booked", "capacity"]).copy()
    d = d[d["capacity"] > 0]
    daily = d.groupby(d["date"].dt.normalize())[["booked", "capacity"]].sum()
    daily["util"] = daily["booked"] / daily["capacity"]
    overall = daily["booked"].sum() / daily["capacity"].sum()
    names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    wd = daily.groupby(daily.index.dayofweek)[["booked", "capacity"]].sum()
    wd["util"] = wd["booked"] / wd["capacity"]
    wd = wd.reindex(range(7)).dropna()
    table = pd.DataFrame({"Day": [names[i] for i in wd.index], "Utilization %": (wd["util"] * 100).round(1).values,
                          "Unused": (wd["capacity"] - wd["booked"]).round(0).values})
    full, quiet = (daily["util"] >= 0.9).mean(), (daily["util"] <= 0.4).mean()
    facts = [f"On average {overall:.0%} of your capacity is used; {max(daily['capacity'].sum() - daily['booked'].sum(), 0):,.0f} slots went unused.",
             f"Busiest day of the week: {table.loc[table['Utilization %'].idxmax(), 'Day']} ({table['Utilization %'].max():.0f}%). "
             f"Quietest: {table.loc[table['Utilization %'].idxmin(), 'Day']} ({table['Utilization %'].min():.0f}%).",
             f"{full:.0%} of days are nearly full (90%+), which may mean turned-away customers; {quiet:.0%} of days are 40% or less."]
    m = daily["booked"].resample("MS").sum() / daily["capacity"].resample("MS").sum()
    if len(m.dropna()) >= 2:
        facts.append(f"Latest month ({m.index[-1]:%b %Y}) utilization was {m.iloc[-1]:.0%}, {m.iloc[-1] - m.iloc[-2]:+.0%} points vs the month before.")
    chart = px.bar(table, x="Day", y="Utilization %")
    chart.update_traces(marker_color=BLUE)
    res = _res("How much of your capacity you use", table, chart, facts)
    res["notes"] = ["Utilization = slots used divided by slots available."]
    return res


def break_even(data):
    s = data["sales"].dropna(subset=["date", "revenue", "cost"])
    e = data["expenses"].dropna(subset=["date", "amount"])
    ms, me = _month(s, "date", "revenue"), _month(e, "date", "amount")
    rev, cost = s["revenue"].sum(), s["cost"].sum()
    if rev <= 0:
        return _res("Break-even", None, None, ["Revenue is zero in your sales file, so break-even cannot be worked out."])
    cm = 1 - cost / rev
    if cm <= 0:
        return _res("Break-even", None, None, [f"Your product costs ({cost:,.0f}) are at least as large as revenue ({rev:,.0f}), "
                                              "so no amount of sales reaches break-even until prices rise or costs fall."])
    fixed = me.iloc[-6:].mean()
    be = fixed / cm
    recent = ms.iloc[-3:].mean()
    idx = ms.index[-6:]
    t = pd.DataFrame({"Month": [f"{x:%b %Y}" for x in idx], "Revenue": ms.reindex(idx).round(0).values, "Break-even": round(be)})
    t["Gap"] = t["Revenue"] - t["Break-even"]
    below = int((t["Gap"] < 0).sum())
    facts = [f"After product costs you keep {cm:.0%} of each sale.",
             f"Your monthly running costs average {fixed:,.0f}, so you need about {be:,.0f} in sales each month to break even.",
             (f"Recent sales average {recent:,.0f}: {abs(recent / be - 1):.0%} {'above' if recent >= be else 'below'} break-even."),
             f"{below} of the last {len(t)} months were below break-even."]
    fig = go.Figure()
    fig.add_bar(x=t["Month"], y=t["Revenue"], name="Revenue", marker_color=BLUE)
    fig.add_scatter(x=t["Month"], y=t["Break-even"], name="Break-even", mode="lines", line=dict(color=RED, width=3, dash="dash"))
    res = _res("Monthly sales needed to break even", t, fig, facts)
    res["notes"] = ["Expenses in your expense file are treated as fixed monthly costs. If they include stock purchases, "
                    "the break-even figure will be too high.",
                    "Product cost comes from the cost column of your sales file."]
    return res


def cash_projection(data):
    s = data["sales"].dropna(subset=["date", "revenue"])
    e = data["expenses"].dropna(subset=["date", "amount"])
    ms, me = _month(s, "date", "revenue"), _month(e, "date", "amount")
    has_cost = "cost" in s.columns and s["cost"].notna().mean() > 0.5
    k = max(1, min(3, len(ms), len(me)))
    rev, exp = ms.iloc[-k:].mean(), me.iloc[-k:].mean()
    cost = _month(s, "date", "cost").iloc[-k:].mean() if has_cost else 0.0
    scen = {"Base case": 1.0, "Revenue 15% lower": 0.85, "Revenue 15% higher": 1.15}
    nxt = [ms.index[-1] + pd.DateOffset(months=i) for i in (1, 2, 3)]
    rows, fig = [], go.Figure()
    for name, f in scen.items():
        monthly = rev * f - cost * f - exp
        cum = [monthly * i for i in (1, 2, 3)]
        rows.append({"Scenario": name, "Monthly profit": round(monthly), "After 3 months": round(cum[2])})
        fig.add_scatter(x=[f"{x:%b %Y}" for x in nxt], y=cum, name=name, mode="lines+markers")
    t = pd.DataFrame(rows)
    base, low = rows[0]["Monthly profit"], rows[1]["Monthly profit"]
    facts = [f"If the last {k} month(s) continue, you earn about {base:,.0f} a month after costs and expenses.",
             f"If revenue drops 15%, that becomes {low:,.0f} a month ({'a loss' if low < 0 else 'still positive'}).",
             f"Over the next 3 months the base case adds up to {rows[0]['After 3 months']:,.0f}."]
    if base < 0:
        facts.append("At the current pace you are losing money each month, so act on costs or sales soon.")
    res = _res("Next 3 months: what could happen", t, fig, facts)
    res["notes"] = [f"The baseline is the average of your last {k} month(s) held flat. It is a scenario, not a prediction.",
                    "The 15% changes are example scenarios to show sensitivity, not forecasts.",
                    "This shows profit, not your bank balance. Add your opening cash to see the balance."]
    return res


REGISTRY = {f.__name__: f for f in [expense_breakdown, profit_overview, receivables_aging, stock_cover, vendor_spend,
                                    budget_vs_actual, staff_productivity, capacity_utilization, break_even, cash_projection]}


def run(fn_name, data):
    return REGISTRY[fn_name](data)
