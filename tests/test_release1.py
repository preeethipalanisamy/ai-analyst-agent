"""Tests for the multi-file engine (datasets, extra analyses, readiness, confidence)."""
import numpy as np
import pandas as pd
from analyst import datasets, engine, profiling


def _bundle():
    rng = np.random.default_rng(0)
    days = pd.date_range("2025-01-01", "2026-03-31", freq="D")
    sales = pd.DataFrame({"date": rng.choice(days, 600), "order_id": range(600), "customer": rng.choice(list("ABCDEFGH"), 600),
                          "product": rng.choice(["Tea", "Coffee", "Milk"], 600), "quantity": rng.integers(1, 4, 600),
                          "revenue": rng.integers(100, 900, 600), "cost": rng.integers(50, 400, 600)})
    exp = pd.DataFrame({"Date": rng.choice(days, 120), "Amount": rng.integers(500, 9000, 120), "Type": rng.choice(["Rent", "Pay"], 120)})
    inv = pd.DataFrame({"Invoice Date": rng.choice(days[-120:], 25), "Customer": rng.choice(list("XYZ"), 25), "Amount": rng.integers(1000, 9000, 25)})
    stock = pd.DataFrame({"Product": ["Tea", "Coffee", "Milk", "Cocoa"], "Stock": [5, 500, 40, 10]})
    exp["Paid To"] = rng.choice(["V1", "V2", "V3"], 120)
    budget = pd.DataFrame({"Type": ["Rent", "Pay"], "Budget": [2000, 5000]})
    staff = pd.DataFrame({"Name": rng.choice(["Asha", "Ravi", "Meena"], 90), "Hours Worked": rng.integers(4, 9, 90),
                          "Sales": rng.integers(2000, 9000, 90), "Date": rng.choice(days, 90)})
    cap = pd.DataFrame({"Date": days[:120], "Booked": rng.integers(5, 20, 120), "Capacity": 20})
    data = {}
    for ds, raw in [("sales", sales), ("expenses", exp), ("invoices", inv), ("inventory", stock),
                    ("budget", budget), ("staff", staff), ("capacity", cap)]:
        std = datasets.standardize(ds, raw, datasets.guess(ds, raw))
        data[ds] = {"name": ds, "raw": raw, "std": std, "prof": profiling.profile(raw, std)}
    return data


def test_column_guessing():
    raw = pd.DataFrame({"Invoice Date": ["2026-01-01"], "Party Name": ["A"], "Invoice Total": [10], "Due Date": ["2026-02-01"]})
    g = datasets.guess("invoices", raw)
    assert g["date"] == "Invoice Date" and g["customer"] == "Party Name" and g["amount"] == "Invoice Total" and g["due_date"] == "Due Date"


def test_templates_load_and_map():
    for ds in datasets.DATASETS:
        raw = datasets.load("t.csv", datasets.template_bytes(ds))
        std = datasets.standardize(ds, raw, datasets.guess(ds, raw))
        assert all(r in std.columns for r in datasets.DATASETS[ds]["required"]), ds


def test_every_question_runs_when_ready():
    data = _bundle()
    for goal, g in engine.scope()["goals"].items():
        for q in engine.question_list(goal):
            c = engine.check(q, data)
            if c["status"] == "ready":
                results, _ = engine.run(q, data)
                assert results and all(r["facts"] for r in results), q["id"]


def test_missing_file_is_reported():
    data = {"sales": _bundle()["sales"]}
    q = next(x for x in engine.question_list("cash_flow") if x["id"] == "receivables_aging")
    c = engine.check(q, data)
    assert c["status"] == "needs_file" and c["missing_files"] == ["invoices"]


def test_confidence_and_depth():
    data = _bundle()
    q = engine.question_list("sales")[1]
    assert engine.confidence(q, data, ["sales"])["level"] in ("High", "Medium", "Low")
    assert engine.depth(0, 3)[1] == "None" and engine.depth(1, 3)[1] == "Basic" and engine.depth(3, 3)[1] == "Full"


def test_scope_references_are_valid():
    sc = engine.scope()
    for c in sc["companies"].values():
        assert all(g in sc["goals"] for g in c["goals"])
    for goal in sc["goals"]:
        assert engine.question_list(goal), goal


def test_new_analyses_produce_facts():
    data = _bundle()
    seen = set()
    for goal in engine.scope()["goals"]:
        for q in engine.question_list(goal):
            if q["kind"] == "extra" and engine.check(q, data)["status"] == "ready":
                results, _ = engine.run(q, data)
                assert results[0]["facts"], q["id"]
                seen.add(q["id"])
    assert {"vendor_spend", "budget_vs_actual", "staff_productivity", "capacity_utilization", "break_even", "cash_projection"} <= seen


def test_every_company_goal_is_defined():
    sc = engine.scope()
    assert len(sc["companies"]) == 12 and len(sc["goals"]) == 10
