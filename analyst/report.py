"""Builds a downloadable Markdown summary of the session."""
from datetime import date


def build(source_name, prof, checks, entries, history):
    ready = sum(1 for c in checks.values() if c["status"] == "ready")
    lines = [f"# AI Analyst Report", f"*Generated {date.today():%d %b %Y} from `{source_name}`*", "",
             "## Data overview",
             f"- Rows: {prof['rows']:,} | Columns: {prof['cols']} | Data quality score: {prof['score']}/100",
             f"- Questions answerable now: {ready} of {len(entries)}"]
    if prof["span"]:
        lines.append(f"- Period covered: {prof['span'][0]:%d %b %Y} to {prof['span'][1]:%d %b %Y}")
    for i in prof["issues"]:
        lines.append(f"- Data issue: {i}")
    lines += ["", "## Questions and answers"]
    if not history:
        lines.append("_No questions asked yet._")
    for h in history:
        lines += ["", f"### {h['q']}", h["answer"], "", "**Key numbers**"] + [f"- {f}" for f in h["facts"]]
        if h.get("missing"):
            lines += ["", "**Not yet answerable (data needed)**"] + [f"- {m}" for m in h["missing"]]
    lines += ["", "---", "Numbers are computed with pandas from the uploaded data; AI is used only for wording."]
    return "\n".join(lines)


def _md_table(df):
    cols = [str(c) for c in df.columns]
    rows = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    rows += ["| " + " | ".join(str(v) for v in r) + " |" for r in df.itertuples(index=False)]
    return "\n".join(rows)


def build_single(out):
    """Markdown version of one generated report (summary first, then details)."""
    q, summ, conf = out["q"], out["summary"], out["confidence"]
    lines = [f"# {q['title']}", f"*Generated {date.today():%d %b %Y}. Data used: {', '.join(out['datasets_used'])}.*", "",
             "## Summary", f"**{summ['headline']}**", ""]
    if out.get("narrative"):
        lines += [out["narrative"], ""]
    lines += ["**Key findings**"] + [f"- {f}" for f in summ["findings"]]
    if summ["actions"]:
        lines += ["", "**Recommended next steps**"] + [f"- {a}" for a in summ["actions"]]
    lines += ["", f"**Confidence: {conf['level']}**"] + [f"- {r}" for r in conf["reasons"]]
    lines += ["", "## Detailed analysis"]
    for r in out["results"]:
        lines += ["", f"### {r['title']}"] + [f"- {f}" for f in r["facts"]]
        if r.get("table") is not None:
            lines += ["", _md_table(r["table"].head(15))]
        lines += [f"- Note: {n}" for n in r.get("notes", [])]
    if out["missing"]:
        lines += ["", "**Not available with your current data**"] + [f"- {m}" for m in out["missing"]]
    lines += ["", "---", "Numbers are computed with pandas from the uploaded data; AI is used only for wording."]
    return "\n".join(lines)
