"""Connects the user's choices (business type, goal) to datasets, readiness checks and analyses."""
from functools import lru_cache
from pathlib import Path
import yaml
from . import analyses, catalog, datasets, extra, readiness


@lru_cache(maxsize=1)
def scope():
    with open(Path(__file__).with_name("scope.yaml"), encoding="utf-8") as f:
        return yaml.safe_load(f)


@lru_cache(maxsize=1)
def _cat():
    c = catalog.load()
    return {e["id"]: e for e in c["questions"]}, {s["id"]: s for s in c["strategies"]}


def question_list(goal_id):
    """The questions offered for a goal, each as a uniform dict."""
    sc, by_id, strat = scope(), *_cat()
    extras = {x["id"]: x for x in sc["extras"]}
    out = []
    for qid in sc["goals"][goal_id]["questions"]:
        if qid in by_id:
            e = by_id[qid]
            out.append({"id": qid, "kind": "sales", "title": e["title"], "example": e["examples"][0],
                        "needs": ["sales"], "entry": e, "action": sc["actions"].get(qid)})
        elif qid in strat:
            s = strat[qid]
            out.append({"id": qid, "kind": "strategy", "title": s["title"], "example": s["examples"][0],
                        "needs": ["sales"], "strategy": s, "action": None})
        elif qid in extras:
            x = extras[qid]
            out.append({"id": qid, "kind": "extra", "title": x["title"], "example": x["example"],
                        "needs": x["needs"], "fn": x["fn"], "action": sc["actions"].get(qid),
                        "requires": x.get("requires", {}), "min_days": x.get("min_days", 0), "beta": x.get("beta", False)})
    return out


def _cols_missing(ds, std):
    return [r for r in datasets.DATASETS[ds]["required"] if not readiness._role_ok(std, r)]


def check(q, data):
    """status: ready | needs_file | needs_data | needs_history, plus a plain-language message."""
    miss = [d for d in q["needs"] if d not in data]
    if miss:
        names = " and ".join(datasets.label(d).lower() for d in miss)
        return {"status": "needs_file", "message": f"Upload your {names} file.", "missing_files": miss, "missing": [], "return_days": 0}
    by_id, _ = _cat()
    if q["kind"] == "sales":
        return readiness.check(q["entry"], data["sales"]["std"])
    if q["kind"] == "strategy":
        cs = [readiness.check(by_id[u], data["sales"]["std"]) for u in q["strategy"]["uses"]]
        ok = [c for c in cs if c["status"] == "ready"]
        if not ok:
            worst = next((c for c in cs if c["status"] == "needs_data"), cs[0])
            return dict(worst, message="None of the parts of this plan can run yet. " + worst["message"])
        msg = "Ready." if len(ok) == len(cs) else f"Ready: {len(ok)} of {len(cs)} parts can run with your data."
        return {"status": "ready", "message": msg, "missing": [], "return_days": 0}
    out = {"status": "ready", "message": "Ready to answer.", "missing": [], "return_days": 0}
    for d in q["needs"]:
        std = data[d]["std"]
        cols = [r for r in (q.get("requires", {}).get(d) or datasets.DATASETS[d]["required"]) if not readiness._role_ok(std, r)]
        if cols:
            names = ", ".join(datasets.DATASETS[d]["roles"][c].split(" (")[0].lower() for c in cols)
            return {"status": "needs_data", "message": f"Your {datasets.label(d).lower()} file needs: {names}.",
                    "missing": [], "missing_cols": [(d, c) for c in cols], "return_days": 14}
        if len(std) < (5 if "date" in std.columns else 1):
            return {"status": "needs_history", "message": f"Your {datasets.label(d).lower()} file has too few rows ({len(std)}).",
                    "missing": [], "return_days": 14}
    need_days = q.get("min_days", 0)
    for d in q["needs"]:
        std = data[d]["std"]
        if need_days and "date" in std.columns and std["date"].notna().any() and readiness.span_days(std) < need_days:
            have = readiness.span_days(std)
            return {"status": "needs_history", "missing": [], "return_days": need_days - have,
                    "message": f"Needs at least {readiness.fmt_days(need_days)} of history in your {datasets.label(d).lower()} file "
                               f"(you have {readiness.fmt_days(have)}). Come back in about {readiness.fmt_days(need_days - have)}."}
    return out


def _safe(title, fn, *args):
    """Run one analysis; if the data defeats it, report that in words instead of crashing."""
    try:
        return fn(*args), None
    except Exception as e:                       # noqa: BLE001 - any failure must reach the user as a message
        return None, f"{title}: could not be calculated with this data ({type(e).__name__}: {str(e)[:80]})"


def run(q, data):
    """Returns (results, missing_notes). A failing analysis is reported in missing_notes, never raised."""
    by_id, _ = _cat()
    stds = {k: v["std"] for k, v in data.items()}
    results, missing = [], []
    if q["kind"] == "sales":
        jobs = [(q["title"], analyses.run, q["entry"]["fn"], stds["sales"])]
    elif q["kind"] == "strategy":
        jobs = []
        for u in q["strategy"]["uses"]:
            c = readiness.check(by_id[u], stds["sales"])
            if c["status"] == "ready":
                jobs.append((by_id[u]["title"], analyses.run, by_id[u]["fn"], stds["sales"]))
            else:
                missing.append(f"{by_id[u]['title']}: {c['message']}")
    else:
        jobs = [(q["title"], extra.run, q["fn"], stds)]
    for title, fn, *args in jobs:
        r, err = _safe(title, fn, *args)
        if r is not None:
            results.append(r)
        else:
            missing.append(err)
    return results, missing


def confidence(q, data, goal_dataset_ids):
    score, reasons = 3, []
    for d in [x for x in q["needs"] if x in data]:
        p, lab = data[d]["prof"], datasets.label(d).lower()
        if p["score"] < 60:
            score -= 2
            reasons.append(f"Data quality of your {lab} file is low ({p['score']}/100), so treat results with care.")
        elif p["score"] < 80:
            score -= 1
            reasons.append(f"Data quality of your {lab} file is fair ({p['score']}/100).")
        if p["rows"] < 100:
            score -= 1
            reasons.append(f"Your {lab} file has only {p['rows']} rows, so patterns may be unreliable.")
    if "sales" in data and "date" in data["sales"]["std"].columns and q["needs"] and "sales" in q["needs"]:
        days = readiness.span_days(data["sales"]["std"])
        if days < 90:
            score -= 1
            reasons.append(f"Only {readiness.fmt_days(days)} of sales history is available.")
    missing_files = [d for d in goal_dataset_ids if d not in data]
    if missing_files:
        reasons.append("Adding " + ", ".join(datasets.label(d).lower() for d in missing_files) + " would make this analysis deeper.")
    if not any("quality" in r or "rows" in r or "history" in r for r in reasons):
        reasons.insert(0, "Your data is clean and large enough for this analysis.")
    level = "High" if score >= 3 else "Medium" if score == 2 else "Low"
    return {"level": level, "reasons": reasons}


def depth(n_uploaded, n_total):
    if n_uploaded <= 0:
        return 0, "None"
    if n_uploaded >= n_total:
        return 3, "Full"
    return (2, "Standard") if n_uploaded >= 2 else (1, "Basic")


def summarize(q, results):
    findings = []
    for i, r in enumerate(results):
        findings += r["facts"][:2] if i == 0 else r["facts"][:1]
    findings = findings[:4]
    headline = findings[0] if findings else "No result could be calculated."
    actions = [q["action"]] if q.get("action") else []
    if q["kind"] == "strategy":
        actions = list(q["strategy"]["playbook"])
    return {"headline": headline, "findings": findings, "actions": actions}


def verdict(score):
    return ("Good", "ready") if score >= 85 else ("Fair", "data") if score >= 65 else ("Needs work", "bad")
