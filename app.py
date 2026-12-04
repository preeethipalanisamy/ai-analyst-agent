"""AI Analyst Agent - Streamlit app.  Run:  streamlit run app.py"""
import io
from pathlib import Path
import pandas as pd
import streamlit as st

from analyst import analyses, catalog, llm, mapping, profiling, readiness, report, router, ui

st.set_page_config(page_title="AI Analyst", page_icon="📊", layout="wide", initial_sidebar_state="auto")
ui.inject()

DATA = Path(__file__).parent / "data"
SAMPLES = {
    "Full e-commerce demo": {"file": DATA / "sample_ecommerce_full.csv",
                             "desc": "24 months of orders with every column. All analyses can run."},
    "Sparse demo": {"file": DATA / "sample_ecommerce_sparse.csv",
                    "desc": "7 weeks, no cost, channel or region. Shows how the readiness check asks for more data."},
}

cat = catalog.load()
ENTRIES, STRATS = cat["questions"], cat["strategies"]
BY_ID = {e["id"]: e for e in ENTRIES}
STRAT_BY_ID = {s["id"]: s for s in STRATS}
cfg = llm.get_config()

if "src" not in st.session_state:
    st.session_state.src = None          # None | ("sample", label) | ("upload", filename, bytes)


def choose_sample(label):
    st.session_state.src = ("sample", label)


def reset_source():
    st.session_state.src = None


@st.cache_data(show_spinner=False)
def read_file(name, content):
    buf = io.BytesIO(content)
    return pd.read_excel(buf) if name.lower().endswith(("xlsx", "xls")) else pd.read_csv(buf)


@st.cache_data(show_spinner=False)
def read_sample(path):
    return pd.read_csv(path)


# ------------------------------------------------------------------ sidebar
src = st.session_state.src
with st.sidebar:
    ui.brand()
    st.write("")
    if src:
        label = src[1]
        st.caption("Dataset")
        st.markdown(f"**{label}**")
        st.button("Switch dataset", on_click=reset_source, width="stretch")
        st.divider()
    st.caption("AI assistance")
    use_ai = st.toggle("Use AI for wording and matching", value=bool(cfg), disabled=not cfg)
    if cfg and use_ai:
        st.markdown(ui.chip("ready", "AI on") + f" &nbsp;<span class='note'>{cfg['provider']} · {cfg['model']}</span>",
                    unsafe_allow_html=True)
        st.caption("Only summary numbers are sent, never raw rows.")
    elif cfg:
        st.markdown(ui.chip("off", "AI off"), unsafe_allow_html=True)
        st.caption("Using built-in wording and offline question matching.")
    else:
        st.markdown(ui.chip("off", "Offline mode"), unsafe_allow_html=True)
        st.caption("No API key found. Everything works with built-in wording. Add a free key to understand more varied questions.")
    st.divider()
    st.caption("Numbers are always computed with pandas. The AI only helps match your question and explain results.")


# ------------------------------------------------------------------ landing
def landing():
    ui.hero()
    st.markdown("### Start with your data")
    cols = st.columns(3, gap="medium")
    for col, (label, info) in zip(cols[:2], SAMPLES.items()):
        with col.container(border=True):
            st.markdown(f"**{label}**")
            st.caption(info["desc"])
            st.button("Use this demo", key="pick_" + label, on_click=choose_sample, args=(label,), width="stretch")
    with cols[2].container(border=True):
        st.markdown("**Your own file**")
        st.caption("CSV or Excel, one row per order line. Up to 50 MB.")
        up = st.file_uploader("Upload CSV or Excel", type=["csv", "xlsx", "xls"], label_visibility="collapsed")
        if up is not None:
            st.session_state.src = ("upload", up.name, up.getvalue())
            st.rerun()
    st.caption("Demo data is synthetic. Uploaded files stay in this session and are not stored.")


raw, source_name = None, ""
if src is not None:
    try:
        if src[0] == "sample":
            raw, source_name = read_sample(SAMPLES[src[1]]["file"]), src[1]
        else:
            raw, source_name = read_file(src[1], src[2]), src[1]
    except Exception as e:
        st.session_state.src = None
        st.error(f"Could not read this file: {e}. Check that it is a valid CSV or Excel file and try again.")
        src = None

if raw is None:
    landing()
    st.stop()

if st.session_state.get("source_key") != (src[0], source_name):      # new dataset: reset session
    st.session_state.update(source_key=(src[0], source_name), history=[], last=None, q="")

# ------------------------------------------------------------------ prepare data
guess = mapping.guess_mapping(raw)
user_map = {}
for role in mapping.ROLES:                       # defaults first so the top bar can use real numbers
    key = f"map_{role}_{source_name}"
    chosen = st.session_state.get(key)
    if chosen is None:
        user_map[role] = guess[role] if guess[role] in raw.columns else None
    else:
        user_map[role] = None if chosen == "— not available —" else chosen

std = mapping.standardize(raw, user_map)
prof = profiling.profile(raw, std)
checks = readiness.evaluate_all(ENTRIES, std)
n_ready = sum(c["status"] == "ready" for c in checks.values())
span_text = ""
if prof["span"]:
    span_text = f"{prof['span'][0]:%d %b %Y} to {prof['span'][1]:%d %b %Y}"
ui.topbar(source_name, prof["rows"], span_text)

tab_ask, tab_health, tab_ready, tab_lib, tab_report = st.tabs(
    ["Ask the analyst", "Data check", "What can I ask?", "Question library", "Report"])


# ------------------------------------------------------------------ answering
def show(res):
    st.markdown(f"#### {res['title']}")
    if res["chart"] is not None:
        st.plotly_chart(res["chart"], width="stretch", theme=None)
    if res["table"] is not None:
        st.dataframe(res["table"], width="stretch", hide_index=True)


def offline_text(results, strategy):
    lines = ["**What the data shows**"] + [f"- {f}" for r in results for f in r["facts"][:3]]
    if strategy:
        lines += ["", "**Suggested actions (general playbook, check against the numbers above)**"] + [f"- {p}" for p in strategy["playbook"]]
    return "\n".join(lines)


def answer(question):
    ai = cfg if (cfg and use_ai) else None
    rt = router.route(question, cat, ai)
    out = {"q": question, "route": rt, "results": [], "missing": [], "text": "", "facts": [], "note": rt.get("note")}
    if rt["kind"] == "readiness":
        out["text"] = "Here is what your data can and cannot answer today. Open the **What can I ask?** tab for the full plan."
        return out
    if rt["kind"] == "none":
        out["suggestions"] = [BY_ID[i]["examples"][0] if i in BY_ID else STRAT_BY_ID[i]["examples"][0] for i in rt["ids"]]
        out["text"] = ("I couldn't match that to something I can analyse reliably, and I never guess. "
                       + ("Did you mean one of these? Click to run it. " if out["suggestions"] else "")
                       + "You can also rephrase, or browse the **Question library** tab. "
                       + ("" if (cfg and use_ai) else "(Connecting a free AI key lets me understand much more varied wording.)"))
        return out
    strategy = STRAT_BY_ID[rt["ids"][0]] if rt["kind"] == "strategy" else None
    ids = strategy["uses"] if strategy else rt["ids"]
    for i in ids:
        e, c = BY_ID[i], checks[i]
        if c["status"] == "ready":
            out["results"].append(analyses.run(e["fn"], std))
        else:
            out["missing"].append(f"{e['title']}: {c['message']}")
    out["facts"] = [f for r in out["results"] for f in r["facts"]]
    if not out["results"]:
        out["text"] = "Your data can't answer this yet. Here is what's needed:"
        return out
    out["text"] = None
    if ai:
        try:
            out["text"] = llm.narrate(ai, question, out["results"], strategy["goal"] if strategy else None,
                                      "; ".join(out["missing"]) or None)
        except llm.LLMError as e:
            out["note"] = f"AI wording unavailable ({e}); showing built-in summary."
    out["text"] = out["text"] or offline_text(out["results"], strategy)
    return out


def set_q(t):
    st.session_state.q, st.session_state.run = t, True


with tab_ask:
    st.subheader("Ask a question")
    ready_examples = [e["examples"][0] for e in ENTRIES if checks[e["id"]]["status"] == "ready" and e["id"] != "data_health"][:30]
    pick = [ready_examples[i] for i in (0, 4, 8, 12) if i < len(ready_examples)]
    pick += [s["examples"][0] for s in STRATS[:2]]

    st.caption("Start from an example")
    grid = st.columns(2, gap="small")
    for n, t in enumerate(pick):
        grid[n % 2].button(t, key="ex_" + t, on_click=set_q, args=(t,), width="stretch")

    st.text_input("Or type your own question", key="q", placeholder="e.g. Which products are losing money?  /  Help me plan marketing")
    go = st.button("Analyze", type="primary")
    if (go or st.session_state.pop("run", False)) and st.session_state.q.strip():
        with st.spinner("Analysing your data..."):
            res = answer(st.session_state.q.strip())
        st.session_state.last = res
        st.session_state.history.append({"q": res["q"], "answer": res["text"] or "", "facts": res["facts"],
                                         "missing": res["missing"]})
    last = st.session_state.last
    if last:
        st.write("")
        with st.container(border=True):
            ui.question_header(last["q"])
            if last["note"]:
                ui.note(last["note"])
            st.markdown(last["text"])
            for t in last.get("suggestions", []):
                st.button(t, key="sg_" + t, on_click=set_q, args=(t,))
        for r in last["results"]:
            with st.container(border=True):
                show(r)
        if last["missing"]:
            st.warning("**Not available with your current data**\n\n" + "\n".join(f"- {m}" for m in last["missing"]))
        with st.expander("How I got this answer"):
            rt = last["route"]
            st.write(f"Matched as **{rt['kind']}** → `{', '.join(rt['ids']) or 'none'}` using **{rt['method']}** matching.")
            st.write("Every number above is calculated with pandas on your data. Key figures used:")
            for f in last["facts"]:
                st.write("• " + f)
    earlier = st.session_state.history[:-1]
    if earlier:
        with st.expander(f"Earlier in this session ({len(earlier)})"):
            for h in reversed(earlier):
                st.markdown(f"**{h['q']}**")
                st.markdown(h["answer"])
                st.divider()

with tab_health:
    st.subheader("Column mapping")
    st.caption("The app guessed what each column means. Fix anything wrong; this is the only setup step.")
    opts = ["— not available —"] + list(raw.columns)
    cols = st.columns(5)
    for i, (role, label) in enumerate(mapping.ROLES.items()):
        default = guess[role] if guess[role] in raw.columns else None
        cols[i % 5].selectbox(label + (" *" if role in mapping.REQUIRED else ""), opts,
                              index=opts.index(default) if default else 0, key=f"map_{role}_{source_name}")
    if not all(user_map.get(r) for r in mapping.REQUIRED):
        st.warning("Please map at least the **date** and **revenue** columns to unlock most analyses.")
    st.write("")
    a, b, c, d = st.columns(4)
    a.metric("Rows", f"{prof['rows']:,}")
    b.metric("Columns", prof["cols"])
    c.metric("Data quality", f"{prof['score']}/100")
    d.metric("Questions answerable", f"{n_ready} of {len(ENTRIES)}")
    if prof["span"]:
        st.caption(f"Period covered: {prof['span'][0]:%d %b %Y} to {prof['span'][1]:%d %b %Y} ({readiness.fmt_days(readiness.span_days(std))})")
    st.subheader("Issues found")
    for i in prof["issues"] or ["No major issues found."]:
        st.write("• " + i)
    with st.expander("Missing values by column"):
        st.dataframe(prof["missing_table"], width="stretch", hide_index=True)
    with st.expander("Preview of your data"):
        st.dataframe(raw.head(50), width="stretch")

with tab_ready:
    st.subheader("What your data can answer today")
    counts = {k: sum(c["status"] == k for c in checks.values()) for k in ui.STATUS}
    m1, m2, m3 = st.columns(3)
    m1.metric("Ready", counts["ready"])
    m2.metric("Needs data", counts["needs_data"])
    m3.metric("Needs more history", counts["needs_history"])
    st.progress(n_ready / len(ENTRIES), text=f"{n_ready} of {len(ENTRIES)} question types are ready")
    plan = readiness.collection_plan(ENTRIES, checks)
    if plan:
        st.markdown("### Data collection plan")
        st.caption("Biggest unlocks first.")
        for p in plan:
            with st.expander(f"Add {p['name']} to unlock {p['unlocks']} more question(s)"):
                st.write(f"**How to collect:** {p['how']}")
                st.write("**Unlocks:** " + "; ".join(p["questions"]))
    waiting = [(e, checks[e["id"]]) for e in ENTRIES if checks[e["id"]]["status"] == "needs_history"]
    if waiting:
        st.markdown("### Waiting for more history")
        for e, c in sorted(waiting, key=lambda x: x[1]["return_days"]):
            st.write(f"• **{e['title']}**: {c['message']}")
    rows = [{"Category": e["category"], "Question type": e["title"], "Status": ui.STATUS[checks[e["id"]]["status"]][1],
             "Details": "" if checks[e["id"]]["status"] == "ready" else checks[e["id"]]["message"]} for e in ENTRIES]
    st.markdown("### Full status")
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

with tab_lib:
    st.subheader("Everything this analyst can answer")
    st.caption("The question catalog is the project's planned scope: each entry defines the data it needs and the analysis it runs.")
    for category in cat["categories"]:
        with st.expander(category):
            for e in [x for x in ENTRIES if x["category"] == category]:
                st.markdown(f"**{e['title']}**  \n*Examples:* " + " · ".join(f"“{x}”" for x in e["examples"])
                            + f"  \n*Needs:* {', '.join(e['requires']) or 'nothing'}"
                            + (f" · {readiness.fmt_days(e['min_days'])} of history" if e["min_days"] else ""))
    with st.expander("Decision questions (strategy mode)"):
        for s in STRATS:
            st.markdown(f"**{s['title']}**  \n*Examples:* " + " · ".join(f"“{x}”" for x in s["examples"])
                        + "  \n*Combines:* " + ", ".join(BY_ID[u]["title"] for u in s["uses"]))

with tab_report:
    st.subheader("Download your session report")
    md = report.build(source_name, prof, checks, ENTRIES, st.session_state.history)
    st.download_button("Download report (Markdown)", md, file_name="analyst_report.md", mime="text/markdown", type="primary")
    with st.expander("Preview report"):
        st.markdown(md)
