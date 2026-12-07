"""Automated QA for the whole app.  Run from the project folder:   python qa/run_qa.py [--quick]

Covers: column recognition for all 12 business types, every question of every goal (full and partial data),
numbers checked against plain pandas, 20 kinds of data-quality damage, report/PDF building, and the Streamlit
script itself (driven with a stand-in Streamlit). Writes qa/QA_REPORT.md.
With real Plotly installed the charts are also validated by Plotly itself; otherwise a strict stand-in is used.
"""
import itertools
import re
import sys
import time
import traceback
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from qa import plotly_stub                      # noqa: E402
PLOTLY = plotly_stub.ensure()
import numpy as np                              # noqa: E402
import pandas as pd                             # noqa: E402
from analyst import datasets, engine, mapping, pdf, profiling, report   # noqa: E402
from qa import companies, mutations             # noqa: E402

QUICK = "--quick" in sys.argv
CHUNK = next((a.split("=")[1] for a in sys.argv if a.startswith("--chunk=")), None)        # e.g. --chunk=0/3
FAILS = defaultdict(list)                       # section -> list of strings
COUNT = Counter()
BAD_TEXT = re.compile(r"\bnan\b|\binf\b|\bNaT\b|\bNone\b|\{|\}", re.I)


def fail(section, msg):
    FAILS[section].append(msg)


def prep(raw_by_ds):
    data = {}
    for ds, raw in raw_by_ds.items():
        g = datasets.guess(ds, raw)
        std = datasets.standardize(ds, raw, g)
        data[ds] = {"name": ds, "raw": raw, "map": g, "std": std, "prof": profiling.profile(raw, std, g)}
    return data


def check_result(r, where):
    for f in r["facts"]:
        if BAD_TEXT.search(f):
            fail("bad text in facts", f"{where}: {f[:110]}")
    t = r.get("table")
    if t is not None and len(t):
        num = t.select_dtypes("number")
        if np.isinf(num.to_numpy(dtype=float, na_value=np.nan)).any():
            fail("infinite values in table", where)
    if not r["facts"]:
        fail("empty facts", where)


def run_question(q, data, where, section="questions", build_reports=False):
    c = engine.check(q, data)
    COUNT["checks"] += 1
    if c["status"] not in ("ready", "needs_file", "needs_data", "needs_history"):
        fail(section, f"{where}: odd status {c['status']}")
    if c["status"] != "ready":
        return c["status"]
    try:
        results, missing = engine.run(q, data)
        COUNT["analyses run"] += 1
        for m in missing:
            if "could not be calculated" in m:
                fail("analysis could not be calculated (handled, but investigate)", f"{where}: {m[:130]}")
        for r in results:
            check_result(r, where)
        out = {"q": q, "results": results, "missing": missing, "narrative": None, "summary": engine.summarize(q, results),
               "confidence": engine.confidence(q, data, [d for d in q["needs"]]), "datasets_used": q["needs"], "period": ""}
        if build_reports:
            report.build_single(out)
            COUNT["markdown built"] += 1
            pdf.build_pdf(out)
            COUNT["pdf built"] += 1
    except Exception as e:
        fail(section, f"{where}: {type(e).__name__}: {str(e)[:120]}")
        return "error"
    return "ready"


t0 = time.time()
CORE = ["date", "revenue", "order_id", "customer", "product", "category", "quantity", "cost", "channel", "region"]
sc = engine.scope()
cids = companies.COMPANIES
if CHUNK:
    i, n = map(int, CHUNK.split("/"))
    cids = cids[i::n]
statuses = defaultdict(Counter)
all_data = {}

# ---------------------------------------------------------------- 1. column recognition + full-data matrix
print(f"[1/6] column recognition and every question for 12 business types (plotly: {PLOTLY})")
for cid in cids:
    data = prep(companies.make(cid))
    all_data[cid] = data
    miss = [r for r in CORE if not data["sales"]["map"].get(r)]
    if miss:
        fail("column recognition (sales)", f"{cid}: not recognised -> {miss}")
    for ds, d in data.items():
        if ds == "sales":
            continue
        gap = [r for r in datasets.DATASETS[ds]["required"] if r not in d["std"].columns]
        if gap:
            fail("column recognition (other files)", f"{cid}/{ds}: required roles missing -> {gap}")
    for goal in sc["companies"][cid]["goals"]:
        for i, q in enumerate(engine.question_list(goal)):
            st = run_question(q, data, f"{cid} > {goal} > {q['id']}", build_reports=(i == 0))
            statuses[cid][st] += 1
            if st != "ready":
                fail("not ready with ALL files present", f"{cid} > {goal} > {q['id']}: {st} ({engine.check(q, data)['message'][:80]})")

# ---------------------------------------------------------------- 2. numbers vs plain pandas
print("[2/6] numbers checked against plain pandas")
def facts_of(qid, data):
    q = next(q for g in sc["goals"] for q in engine.question_list(g) if q["id"] == qid)
    r, _ = engine.run(q, data)
    return " ".join(f for x in r for f in x["facts"])
for cid in cids:
    data, raw = all_data[cid], all_data[cid]["sales"]["raw"]
    c = companies.P[cid]["c"]
    total = pd.to_numeric(raw[c["revenue"]]).sum()
    top = raw.groupby(c["product"])[c["revenue"]].sum().idxmax()
    checks = [("kpi_summary", f"{total:,.0f}", "total revenue"), ("top_products", top, "top product name")]
    e = data["expenses"]["raw"]
    ecol = [x for x in e.columns if x in ("amount", "Amount Paid")][0]
    checks.append(("expense_breakdown", f"{e[ecol].sum():,.0f}", "total expenses"))
    iv = data["invoices"]["raw"]
    am, pa = [x for x in iv.columns if x in ("amount", "Invoice Total")][0], [x for x in iv.columns if x in ("paid_amount", "Amount Received")][0]
    checks.append(("receivables_aging", f"{(iv[am] - iv[pa]).clip(lower=0).sum():,.0f}", "outstanding invoices"))
    for qid, needle, label in checks:
        COUNT["numeric checks"] += 1
        try:
            if needle not in facts_of(qid, data):
                fail("numbers differ from pandas", f"{cid}: {label} expected '{needle}' in {qid}")
        except Exception as ex:
            fail("numbers differ from pandas", f"{cid}: {qid} crashed {ex}")

# ---------------------------------------------------------------- 3. partial data: every subset of each goal's files
print("[3/6] every combination of files for every goal")
for k, (goal, g) in enumerate(sc["goals"].items()):
    ids = [x["id"] for x in g["datasets"]]
    cid = cids[k % len(cids)]
    for r in range(1, len(ids) + 1):
        for sub in itertools.combinations(ids, r):
            data = {d: all_data[cid][d] for d in sub}
            for q in engine.question_list(goal):
                run_question(q, data, f"{cid} > {goal} > files={sub} > {q['id']}", section="partial data")
    data = {}
    for q in engine.question_list(goal):          # no files at all must never crash either
        c = engine.check(q, data)
        if c["status"] != "needs_file":
            fail("partial data", f"{goal}/{q['id']}: with no files expected needs_file, got {c['status']}")

# ---------------------------------------------------------------- 4. data-quality damage
print("[4/6] data-quality damage (20 kinds) on the sales file")
sales_ids = []
for g in sc["goals"]:
    for q in engine.question_list(g):
        if q["kind"] in ("sales", "strategy") and q["id"] not in sales_ids:
            sales_ids.append(q["id"])
qmap = {q["id"]: q for g in sc["goals"] for q in engine.question_list(g)}
mut_companies = cids[:4] if QUICK else cids
for cid in mut_companies:
    cmap = companies.P[cid]["c"]
    base = companies.make(cid)["sales"]
    for name, fn in mutations.MUTATIONS.items():
        COUNT["damaged files"] += 1
        try:
            damaged = fn(base.copy(), cmap)                                   # then through the real file reader
            raw = datasets.load("damaged.csv", damaged.to_csv(index=False).encode("utf-8"))
            data = prep({"sales": raw})
            if name in mutations.PARSE_OK:
                for role in ("revenue", "date"):
                    if data["sales"]["std"][role].notna().mean() < 0.95:
                        fail("damaged data: reading values", f"{cid} / {name}: only {data['sales']['std'][role].notna().mean():.0%} of {role} values were read")
        except Exception as e:
            if name in mutations.EXPECT_LOAD_ERROR:
                continue
            fail("damaged data: loading", f"{cid} / {name}: {type(e).__name__}: {str(e)[:100]}")
            continue
        for qid in sales_ids:
            run_question(qmap[qid], data, f"{cid} / {name} / {qid}", section="damaged data: analyses")
        issues = " ".join(data["sales"]["prof"]["issues"]).lower()
        want = mutations.DETECT.get(name)
        if want and want not in issues:
            fail("damage not reported by the data check", f"{cid} / {name}: expected '{want}' in issues -> {issues[:100]}")

# ---------------------------------------------------------------- 5. the Streamlit script
print("[5/6] the app script, with a stand-in Streamlit")
from qa import fake_streamlit                  # noqa: E402
app_pairs = [(c, g) for c in cids for g in sc["companies"][c]["goals"]]
if QUICK:
    app_pairs = app_pairs[::6]
for cid, goal in app_pairs:
    raw = {ds: d["raw"] for ds, d in all_data[cid].items()}
    files = {ds: (f"{ds}.csv", df.to_csv(index=False).encode()) for ds, df in raw.items()}
    for q in engine.question_list(goal)[:2]:
        COUNT["app runs"] += 1
        try:
            ss = fake_streamlit.run_app(ROOT, {"company": cid, "goal": goal}, files, q["id"])
            if not ss.get("out") or not ss["out"].get("pdf"):
                fail("app script", f"{cid} > {goal} > {q['id']}: no report/PDF produced")
        except Exception as e:
            fail("app script", f"{cid} > {goal} > {q['id']}: {type(e).__name__}: {str(e)[:150]}")

# ---------------------------------------------------------------- report
print("[6/6] writing report")
dur = time.time() - t0
L = ["# QA report", "", f"Run on {pd.Timestamp.today():%d %b %Y}; Plotly: **{PLOTLY}**; mode: {'quick' if QUICK else 'full'}; took {dur:.0f}s.", "",
     "## What was run", ""] + [f"- {k}: {v}" for k, v in COUNT.items()]
L += ["", "## Readiness with all files present (business type: ready / total checked)", ""]
for cid in cids:
    s = statuses[cid]
    L.append(f"- {cid}: {s['ready']} ready of {sum(s.values())}" + (f"  (not ready: {dict((k, v) for k, v in s.items() if k != 'ready')})" if len(s) > 1 else ""))
L += ["", "## Failures", ""]
if not FAILS:
    L.append("None.")
for sec, items in FAILS.items():
    L += [f"### {sec} ({len(items)})"] + [f"- {x}" for x in items[:40]] + ([f"- ... and {len(items) - 40} more"] if len(items) > 40 else [])
(Path(__file__).parent / (f"QA_REPORT.chunk{CHUNK.replace('/', 'of')}.md" if CHUNK else "QA_REPORT.md")).write_text("\n".join(L), encoding="utf-8")
print("\n".join(L[:12 + len(COUNT)]))
print(f"\nFAILURE GROUPS: {len(FAILS)}  total: {sum(len(v) for v in FAILS.values())}")
for sec, items in FAILS.items():
    print(f"  {sec}: {len(items)}   e.g. {items[0][:140]}")
