"""Synthetic data for all 12 business types, each using its OWN everyday column names,
so the column recognition is tested as well as the analyses."""
import numpy as np
import pandas as pd

# role -> column name used by that business type in its sales file
P = {
 "retail": dict(c=dict(date="Bill Date", order_id="Bill No", customer="Customer Name", product="Item Name", category="Category", quantity="Qty", revenue="Amount", cost="Cost", channel="Source", region="Branch"),
                items=["Rice 5kg", "Atta 10kg", "Sugar 1kg", "Tea 250g", "Soap", "Shampoo", "Biscuits", "Oil 1L"], cats=["Grocery", "Personal care", "Snacks"], ch=["Walk-in", "Phone", "WhatsApp"], rg=["Main St", "Mall"], daily=14, price=(30, 600)),
 "ecommerce": dict(c=dict(date="order_date", order_id="order_id", customer="customer_id", product="product", category="category", quantity="quantity", revenue="revenue", cost="cost", channel="channel", region="region"),
                items=["Phone case", "Earbuds", "Yoga mat", "Water bottle", "Backpack", "Desk lamp", "Notebook", "Cable"], cats=["Accessories", "Fitness", "Home"], ch=["Website", "Amazon", "Instagram"], rg=["North", "South", "East"], daily=16, price=(200, 3000)),
 "restaurant": dict(c=dict(date="Bill Date", order_id="Bill No", customer="Customer", product="Menu Item", category="Category", quantity="Qty", revenue="Total", cost="Food Cost", channel="Order Type", region="Outlet"),
                items=["Biryani", "Dosa", "Parotta", "Filter Coffee", "Fried Rice", "Gulab Jamun", "Veg Meals", "Chicken 65"], cats=["Main", "Beverage", "Dessert"], ch=["Dine-in", "Takeaway", "Delivery"], rg=["Adyar", "Anna Nagar"], daily=18, price=(40, 350)),
 "wholesale": dict(c=dict(date="Invoice Date", order_id="Invoice No", customer="Party Name", product="Product", category="Group", quantity="Quantity", revenue="Invoice Value", cost="Purchase Cost", channel="Sales Mode", region="Area"),
                items=["Rice bag", "Dal bag", "Oil tin", "Flour bag", "Spice box", "Tea carton", "Soap carton", "Salt bag"], cats=["Staples", "Oils", "FMCG"], ch=["Arun", "Bala", "Chitra"], rg=["Zone A", "Zone B", "Zone C"], daily=6, price=(800, 9000)),
 "services": dict(c=dict(date="Date", order_id="Invoice", customer="Client", product="Service", category="Service Type", quantity="Hours", revenue="Fee", cost="Direct Cost", channel="Referral Source", region="City"),
                items=["Audit", "Tax filing", "Consulting", "Website build", "SEO retainer", "Training", "Design", "Support plan"], cats=["Finance", "Digital", "Advisory"], ch=["Referral", "Google", "LinkedIn"], rg=["Chennai", "Bengaluru"], daily=3, price=(2000, 40000)),
 "subscription": dict(c=dict(date="Payment Date", order_id="Txn ID", customer="Member ID", product="Plan", category="Plan Type", quantity="Months", revenue="Amount Paid", cost="Cost to Serve", channel="Signup Channel", region="Country"),
                items=["Basic", "Pro", "Team", "Family", "Student", "Annual", "Premium", "Trial+"], cats=["Individual", "Group"], ch=["Organic", "Ads", "Referral"], rg=["India", "UAE", "UK"], daily=9, price=(299, 4999)),
 "manufacturing": dict(c=dict(date="Invoice Date", order_id="Invoice No", customer="Customer", product="Product Code", category="Product Line", quantity="Units", revenue="Sales Value", cost="Production Cost", channel="Sales Channel", region="Region"),
                items=["PX-100", "PX-200", "RK-10", "RK-20", "TL-5", "TL-9", "ZZ-1", "ZZ-2"], cats=["Line A", "Line B", "Line C"], ch=["Direct", "Dealer", "Online"], rg=["North", "South"], daily=5, price=(1500, 30000)),
 "clinic_salon": dict(c=dict(date="Visit Date", order_id="Receipt No", customer="Patient ID", product="Treatment", category="Treatment Type", quantity="Sessions", revenue="Fee Charged", cost="Consumables Cost", channel="Referred By", region="Branch"),
                items=["Haircut", "Facial", "Consultation", "Scaling", "Massage", "Colouring", "X-ray", "Checkup"], cats=["Hair", "Skin", "Dental"], ch=["Walk-in", "Doctor", "Friend"], rg=["Branch 1", "Branch 2"], daily=11, price=(300, 6000)),
 "education": dict(c=dict(date="Payment Date", order_id="Receipt", customer="Student ID", product="Course", category="Program", quantity="Seats", revenue="Fee Paid", cost="Delivery Cost", channel="Lead Source", region="Centre"),
                items=["Python", "Excel", "IELTS", "Maths 10", "Physics 12", "Spoken English", "Data Science", "Tally"], cats=["Tech", "School", "Language"], ch=["Walk-in", "Instagram", "Referral"], rg=["Centre 1", "Centre 2"], daily=4, price=(2000, 45000)),
 "hospitality": dict(c=dict(date="Booking Date", order_id="Booking ID", customer="Guest ID", product="Room Type", category="Package", quantity="Nights", revenue="Revenue", cost="Cost", channel="Booking Channel", region="Property"),
                items=["Standard", "Deluxe", "Suite", "Family room", "Cottage", "Dorm", "Villa", "Tent"], cats=["Room only", "Breakfast", "Full board"], ch=["Direct", "OTA", "Agent"], rg=["Hill", "Beach"], daily=6, price=(1500, 20000)),
 "agri": dict(c=dict(date="Sale Date", order_id="Lot No", customer="Buyer", product="Crop", category="Crop Type", quantity="Quantity (kg)", revenue="Sale Amount", cost="Production Cost", channel="Market", region="District"),
                items=["Paddy", "Tomato", "Onion", "Banana", "Coconut", "Turmeric", "Groundnut", "Milk"], cats=["Grain", "Vegetable", "Fruit"], ch=["Mandi", "Direct", "Co-op"], rg=["Salem", "Erode", "Theni"], daily=5, price=(500, 15000)),
 "construction": dict(c=dict(date="Invoice Date", order_id="Invoice No", customer="Client", product="Project", category="Work Type", quantity="Units", revenue="Billed Amount", cost="Direct Cost", channel="Source", region="Site"),
                items=["Villa A", "Mall fit-out", "Road 4", "Bridge 2", "School block", "Warehouse", "Flats 12", "Temple"], cats=["Civil", "Interior", "Roads"], ch=["Tender", "Referral", "Repeat"], rg=["Site 1", "Site 2", "Site 3"], daily=2, price=(20000, 400000)),
}
COMPANIES = list(P)


def _h(s):                    # stable across runs (Python's hash() is randomised)
    return sum((i + 1) * ord(c) for i, c in enumerate(s))


def sales(cid, seed=0, months=14):
    p, rng = P[cid], np.random.default_rng(_h(cid) % 1000 + seed)
    days = pd.date_range("2025-01-01", periods=int(months * 30.4))
    price = {it: rng.uniform(*p["price"]) for it in p["items"]}
    cat = {it: p["cats"][i % len(p["cats"])] for i, it in enumerate(p["items"])}
    ncust = 300
    rows, oid = [], 0
    for d in days:
        n = rng.poisson(p["daily"] * (1 + 0.01 * (d.month % 12)) * (1.3 if d.dayofweek >= 5 else 1.0))
        for _ in range(n):
            oid += 1
            cu = f"CU{rng.integers(1, ncust):04d}"
            ch, rg = rng.choice(p["ch"]), rng.choice(p["rg"])
            for it in rng.choice(p["items"], size=int(rng.integers(1, 3)), replace=False):
                q = int(rng.integers(1, 5))
                rev = round(price[it] * q, 2)
                rows.append({p["c"]["date"]: d.strftime("%Y-%m-%d"), p["c"]["order_id"]: f"{cid[:3].upper()}-{oid:06d}", p["c"]["customer"]: cu,
                             p["c"]["product"]: it, p["c"]["category"]: cat[it], p["c"]["quantity"]: q, p["c"]["revenue"]: rev,
                             p["c"]["cost"]: round(rev * rng.uniform(0.45, 0.8), 2), p["c"]["channel"]: ch, p["c"]["region"]: rg})
    return pd.DataFrame(rows)


def others(cid, sales_df, seed=0):
    """expenses, invoices, inventory, budget, staff, capacity with alternate everyday names."""
    rng = np.random.default_rng(seed + 7)
    p = P[cid]
    prod, cust, datec = p["c"]["product"], p["c"]["customer"], p["c"]["date"]
    months = pd.date_range("2025-01-01", periods=14, freq="MS")
    heads = ["Rent", "Salaries", "Utilities", "Marketing", "Supplies", "Maintenance"]
    exp = [(m + pd.Timedelta(days=int(rng.integers(0, 27))), int(rng.integers(2000, 90000)) if h != "Salaries" else int(rng.integers(80000, 120000)), h, f"Vendor {h[:3]}")
           for m in months for h in heads]
    alt = _h(cid) % 2 == 0
    e = pd.DataFrame(exp, columns=["date", "amount", "category", "vendor"])
    e["date"] = e["date"].dt.strftime("%Y-%m-%d")
    if alt:
        e = e.rename(columns={"date": "Payment Date", "amount": "Amount Paid", "category": "Expense Head", "vendor": "Paid To"})
    custs = sorted(sales_df[cust].unique())[:12]
    today = pd.Timestamp.today().normalize()
    inv = []
    for k in range(40):
        d = today - pd.Timedelta(days=int(rng.integers(5, 300)))
        amt = int(rng.integers(5000, 80000))
        paid = amt if rng.random() < 0.6 else (0 if rng.random() < 0.7 else amt // 2)
        inv.append({"date": d.strftime("%Y-%m-%d"), "customer": custs[k % len(custs)], "amount": amt, "due_date": (d + pd.Timedelta(days=30)).strftime("%Y-%m-%d"),
                    "paid_amount": paid, "status": "Paid" if paid == amt else ("Partial" if paid else "Unpaid")})
    inv = pd.DataFrame(inv)
    if alt:
        inv = inv.rename(columns={"date": "Invoice Date", "customer": "Client", "amount": "Invoice Total", "due_date": "Due On", "paid_amount": "Amount Received", "status": "Payment Status"})
    items = p["items"]
    stock = pd.DataFrame({"product": items, "on_hand": rng.integers(0, 400, len(items)), "unit_cost": rng.integers(20, 500, len(items)), "reorder_level": rng.integers(10, 60, len(items))})
    stock.loc[0, "product"] = items[0]
    if alt:
        stock = stock.rename(columns={"product": "Item", "on_hand": "Closing Stock", "unit_cost": "Cost Price", "reorder_level": "Min Stock"})
    else:
        stock["product"] = stock["product"]
    # inventory product names must match the sales file's product column values, whatever the header is called
    bud = pd.DataFrame([{"category": h, "budget": int(rng.integers(5000, 100000)), "date": m.strftime("%Y-%m-%d")} for m in months[-6:] for h in heads + ["Training"]])
    if alt:
        bud = bud.rename(columns={"category": "Head", "budget": "Planned", "date": "Month"})
    people = ["Asha", "Bala", "Chitra", "Dev", "Esha", "Farid"]
    staff = pd.DataFrame([{"date": d.strftime("%Y-%m-%d"), "employee": pe, "hours": int(rng.integers(5, 10)), "output": int(rng.integers(3000, 15000))}
                          for d in pd.date_range("2026-01-05", periods=70) for pe in people if rng.random() < 0.7])
    if alt:
        staff = staff.rename(columns={"date": "Work Date", "employee": "Employee", "hours": "Hours Worked", "output": "Sales Billed"})
    cap = pd.DataFrame([{"date": d.strftime("%Y-%m-%d"), "booked": int(rng.integers(10, 60)), "capacity": 60, "resource": "Main"} for d in pd.date_range("2026-01-05", periods=84)])
    if alt:
        cap = cap.rename(columns={"date": "Date", "booked": "Rooms Sold", "capacity": "Total Rooms", "resource": "Room Type"})
    return {"expenses": e, "invoices": inv, "inventory": stock, "budget": bud, "staff": staff, "capacity": cap}


def make(cid, seed=0):
    s = sales(cid, seed)
    out = {"sales": s}
    out.update(others(cid, s, seed))
    return out
