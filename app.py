"""Business Analyst - Streamlit app.  Run:  streamlit run app.py"""
import hashlib
import html
from pathlib import Path
import streamlit as st

from analyst import datasets, engine, intake, llm, pdf, profiling, readiness, report, ui

st.set_page_config(page_title="Business Analyst", page_icon="📊", layout="wide", initial_sidebar_state="collapsed")
ui.inject()

SC = engine.scope()
cfg = llm.get_config()
S = st.session_state
S.setdefault("files", {})        # dataset id -> (filename, bytes)
S.setdefault("upn", {})          # dataset id -> counter used to reset an uploader
S.setdefault("qid", None)
S.setdefault("out", None)
S.setdefault("grids", {})        # dataset id -> editable table from a photo
S.setdefault("gridn", {})        # dataset id -> counter that resets the table editor
NA = "— not available —"
LEVEL_KIND = {"High": "ready", "Medium": "data", "Low": "bad"}


@st.cache_data(show_spinner=False)
def load_cached(name, content):
    return datasets.load(name, content)


# ------------------------------------------------------------------ callbacks
def on_company():
    S.goal, S.qid = None, None


def on_goal():
    S.qid = None


def choose(qid):
    S.qid = qid


def remove_file(ds):
    S.files.pop(ds, None)
    S.upn[ds] = S.upn.get(ds, 0) + 1


def load_example():
    p = Path(__file__).parent / "data" / "sample_ecommerce_full.csv"
    S.files["sales"] = ("example_sales.csv", p.read_bytes())


# ------------------------------------------------------------------ sidebar
with st.sidebar:
    ui.brand()
    st.write("")
    st.caption("AI assistance")
    use_ai = st.toggle("Use AI to explain results", value=bool(cfg), disabled=not cfg)
    if cfg and use_ai:
        st.markdown(ui.chip("ready", "AI on") + f" <span class='note'>{cfg['provider']} · {cfg['model']}</span>", unsafe_allow_html=True)
    else:
        st.markdown(ui.chip("off", "AI off" if cfg else "Offline mode"), unsafe_allow_html=True)
    st.caption("Numbers are always calculated with pandas. AI only wraps the result in plain language, "
               "and only summary numbers are sent, never your raw rows. The one exception: if you choose to read a "
               "photo of paper records, that photo is sent to the AI provider.")


# ------------------------------------------------------------------ report rendering
def render_report(out):
    q = out["q"]
    if not out["results"]:
        st.markdown(f"## {q['title']}")
        st.warning("**This analysis could not be completed with your data.**\n\n" + "\n".join(f"- {m}" for m in out["missing"])
                   + "\n\nCheck the Data quality and collection plan tab, and the column matching in step 2.")
        return
    summ, conf = out["summary"], out["confidence"]
    st.markdown(f"## {q['title']}")
    chips = ui.chip(LEVEL_KIND[conf["level"]], f"Confidence: {conf['level']}") + " " + \
        " ".join(ui.chip("off", u) for u in out["datasets_used"]) + (" " + ui.chip("off", out["period"]) if out["period"] else "")
    st.markdown(f'<div class="q-meta">{chips}</div>', unsafe_allow_html=True)

    ui.eyebrow("Summary for decision makers")
    ui.headline(summ["headline"])
    if out["ai_note"]:
        ui.note(out["ai_note"])
    rest = summ["findings"][1:]
    cols = st.columns(2, gap="medium")
    for i, f in enumerate(rest):
        with cols[i % 2]:
            ui.finding(f)
    main = next((r for r in out["results"] if r["chart"] is not None), None)
    if main:
        with st.container(border=True):
            st.plotly_chart(main["chart"], width="stretch", theme=None)
    if out["narrative"]:
        with st.container(border=True):
            st.markdown("**In plain language**")
            st.markdown(out["narrative"])
    if summ["actions"]:
        ui.eyebrow("Recommended next steps")
        for a in summ["actions"]:
            st.markdown("- " + a)
    ui.eyebrow("How much to trust this")
    st.markdown(ui.chip(LEVEL_KIND[conf["level"]], f"{conf['level']} confidence"), unsafe_allow_html=True)
    for r in conf["reasons"]:
        st.markdown("- " + r)

    st.divider()
    ui.eyebrow("Detailed analysis for analysts")
    for r in out["results"]:
        with st.container(border=True):
            st.markdown(f"#### {r['title']}")
            if r["chart"] is not None and r is not main:
                st.plotly_chart(r["chart"], width="stretch", theme=None)
            if r["table"] is not None:
                st.dataframe(r["table"], width="stretch", hide_index=True)
            for title, t in r.get("extra_tables", []):
                st.markdown(f"**{title}**")
                st.dataframe(t, width="stretch", hide_index=True)
            if r["facts"]:
                st.markdown("**Key numbers**")
                for f in r["facts"]:
                    st.markdown("- " + f)
            if r.get("notes"):
                st.markdown("**Assumptions**")
                for n in r["notes"]:
                    st.markdown("- " + n)
    if out["missing"]:
        st.warning("**Not available with your current data**\n\n" + "\n".join(f"- {m}" for m in out["missing"]))
    if "pdf" not in out:
        try:
            out["pdf"] = pdf.build_pdf(out)
        except Exception as e:
            out["pdf"], out["pdf_error"] = None, str(e)[:150]
    d1, d2 = st.columns(2, gap="small")
    if out["pdf"]:
        d1.download_button("Download PDF report", out["pdf"], file_name="business_report.pdf", mime="application/pdf",
                           type="primary", width="stretch")
    else:
        d1.caption(f"PDF could not be created ({out.get('pdf_error')}). Use the Markdown download.")
    d2.download_button("Download as Markdown", report.build_single(out), file_name="business_report.md",
                       mime="text/markdown", width="stretch")
    ui.note("In the PDF, names written in scripts other than Latin, Greek or Cyrillic may not display. The Markdown file keeps them.")


def generate(q, data, goal_id, key):
    results, missing = engine.run(q, data)
    narrative, ai_note = None, None
    ai = cfg if (cfg and use_ai) else None
    if ai:
        try:
            narrative = llm.narrate(ai, q["example"], results, q["strategy"]["goal"] if q["kind"] == "strategy" else None,
                                    "; ".join(missing) or None)
        except llm.LLMError as e:
            ai_note = f"AI wording unavailable ({e}). Showing the calculated results only."
    period = ""
    if "sales" in q["needs"] and data["sales"]["prof"]["span"]:
        a, b = data["sales"]["prof"]["span"]
        period = f"{a:%b %Y} to {b:%b %Y}"
    return {"key": key, "q": q, "results": results, "missing": missing, "narrative": narrative, "ai_note": ai_note,
            "summary": engine.summarize(q, results),
            "confidence": engine.confidence(q, data, [x["id"] for x in SC["goals"][goal_id]["datasets"]]),
            "datasets_used": [datasets.label(d) for d in q["needs"] if d in data], "period": period}


def quality_tab(goal_id, qs, checks, data):
    gd = SC["goals"][goal_id]["datasets"]
    ui.eyebrow("Your files")
    if not data:
        st.info("Upload a file in step 2 to see its quality check.")
    for ds, d in data.items():
        p = d["prof"]
        word, kind = engine.verdict(p["score"])
        with st.container(border=True):
            a, b = st.columns([3, 1])
            a.markdown(f"**{datasets.label(ds)}** · {d['name']} · {p['rows']:,} rows")
            b.markdown(ui.chip(kind, f"{word} · {p['score']}/100"), unsafe_allow_html=True)
            if p["span"]:
                ui.note(f"Period covered: {p['span'][0]:%d %b %Y} to {p['span'][1]:%d %b %Y} ({readiness.fmt_days(readiness.span_days(d['std']))})")
            for i in p["issues"] or ["No major issues found."]:
                st.markdown("- " + i)
            with st.expander("Missing values by column"):
                st.dataframe(p["missing_table"], width="stretch", hide_index=True)

    absent = [x for x in gd if x["id"] not in data]
    if absent:
        ui.eyebrow("Data you could still add")
        for x in absent:
            D = datasets.DATASETS[x["id"]]
            unlocks = [q["title"] for q in qs if x["id"] in q["needs"]]
            with st.container(border=True):
                st.markdown(f"**{D['label']}**")
                st.caption(x["why"])
                if unlocks:
                    st.markdown("Unlocks: " + "; ".join(unlocks))
                st.markdown("**How to start collecting**")
                for h in D["how"]:
                    st.markdown("- " + h)
                st.markdown(f"**How much history:** {D['history']}")
                st.download_button("Download blank template (CSV)", datasets.template_bytes(x["id"]),
                                   file_name=f"{x['id']}_template.csv", mime="text/csv", key=f"dq_tpl_{x['id']}")

    stuck = [(q, checks[q["id"]]) for q in qs if checks[q["id"]]["status"] in ("needs_data", "needs_history")]
    entries = [q["entry"] for q in qs if q["kind"] == "sales"]
    plan = readiness.collection_plan(entries, {e["id"]: checks[e["id"]] for e in entries}) if "sales" in data and entries else []
    if stuck or plan:
        ui.eyebrow("What is holding back other questions")
        for p in plan:
            with st.expander(f"Add {p['name'].lower()} to unlock {p['unlocks']} more question(s)"):
                st.markdown(f"**How to collect:** {p['how']}")
                st.markdown("**Unlocks:** " + "; ".join(p["questions"]))
        for q, c in stuck:
            if q["kind"] != "sales":
                st.markdown(f"- **{q['title']}**: {c['message']}")
        waiting = [(q, c) for q, c in stuck if c["status"] == "needs_history" and q["kind"] == "sales"]
        for q, c in sorted(waiting, key=lambda x: x[1]["return_days"]):
            st.markdown(f"- **{q['title']}**: {c['message']}")

    ui.eyebrow("Good record-keeping habits for this goal")
    seen = []
    for x in gd:
        for h in datasets.DATASETS[x["id"]]["maintain"]:
            if h not in seen:
                seen.append(h)
    for h in seen:
        st.markdown("- " + h)


# ------------------------------------------------------------------ paper records helper
def records_helper(ds):
    mode = st.radio("How do you want to add them?", ["Photo of paper records", "Type them in"], key=f"mode_{ds}",
                    horizontal=True, label_visibility="collapsed")
    grid = None
    if mode.startswith("Photo"):
        ai = cfg if (cfg and use_ai) else None
        img = st.file_uploader("Photo", type=["png", "jpg", "jpeg", "webp"], key=f"img_{ds}", label_visibility="collapsed")
        if not ai:
            ui.note("Reading photos needs AI. Add a free Gemini or Groq key in Secrets and switch AI on, or use Type them in.")
        else:
            ui.note(f"The photo itself is sent to {cfg['provider']} so it can be read. Do not upload photos with information you cannot share. "
                    "Take it flat, in good light, one page at a time.")
            if img is not None and st.button("Read the photo", key=f"read_{ds}"):
                with st.spinner("Reading your photo..."):
                    try:
                        S.grids[ds] = intake.extract(ai, img.getvalue(), ds)
                        S.gridn[ds] = S.gridn.get(ds, 0) + 1
                    except (llm.LLMError, ValueError) as e:
                        st.error(f"Could not read this photo: {e}. Try a clearer, flatter photo, or type the rows in.")
        grid = S.grids.get(ds)
    else:
        grid = intake.blank_grid(ds)
    if grid is not None:
        st.caption("Check every row and fix mistakes, especially digits, names and dates. Add rows at the bottom of the table.")
        edited = st.data_editor(grid, num_rows="dynamic", key=f"ed_{ds}_{S.gridn.get(ds, 0)}", width="stretch")
        if st.button("Use these rows", key=f"use_{ds}", type="primary"):
            csv = intake.grid_to_csv(edited)
            if csv is None:
                st.warning("Add at least one row first.")
            else:
                S.files[ds] = (f"{ds}_entered.csv", csv)
                st.rerun()


# ------------------------------------------------------------------ analyze tab
def analyze():
    ui.step(1, "Tell us about your business", "Pick your business type and the decision you want help with.")
    c1, c2 = st.columns(2, gap="medium")
    company = c1.selectbox("Business type", list(SC["companies"]), index=None, key="company", on_change=on_company,
                           format_func=lambda k: SC["companies"][k]["label"], placeholder="Choose your business type")
    goal_opts = SC["companies"][company]["goals"] if company else []
    goal = c2.selectbox("What do you want to improve?", goal_opts, index=None, key="goal", on_change=on_goal,
                        format_func=lambda g: SC["goals"][g]["label"], disabled=not company,
                        placeholder="Choose a goal" if company else "Choose a business type first")
    if company:
        ui.note(SC["companies"][company]["blurb"])
    if not (company and goal):
        ui.callout("<b>What happens next.</b> You will see which files are needed, upload them, choose a question, "
                   "and get a report with a plain-language summary on top and the detailed numbers below.")
        return
    g, co = SC["goals"][goal], SC["companies"][company]

    # ---- step 2: data
    ui.step(2, "Add your data", f"{g['blurb']}. Upload at least one file. More files make the analysis deeper. "
                                f"Tip: {co['record_hint'].lower()}.")
    gd = g["datasets"]
    cols = st.columns(2, gap="medium")
    for i, item in enumerate(gd):
        ds, D = item["id"], datasets.DATASETS[item["id"]]
        with cols[i % 2].container(border=True):
            tag = ui.chip("ready", "Core") if item["role"] == "core" else ui.chip("history", "Adds depth")
            st.markdown(f"**{D['label']}** &nbsp;{tag}", unsafe_allow_html=True)
            st.caption(item["why"])
            need = ", ".join(D["roles"][r].split(" (")[0].lower() for r in D["required"])
            more = [D["roles"][r].split(" (")[0].lower() for r in D["roles"] if r not in D["required"]]
            ui.note(f"Must include: {need}." + (f" Helpful extras: {', '.join(more[:6])}." if more else ""))
            up = st.file_uploader(f"Upload {D['label']}", type=["csv", "xlsx", "xls"], key=f"up_{ds}_{S.upn.get(ds, 0)}",
                                  label_visibility="collapsed")
            if up is not None:
                S.files[ds] = (up.name, up.getvalue())
            elif ds in S.files:
                st.markdown(f"Using **{S.files[ds][0]}**")
                st.button("Remove file", key=f"rm_{ds}", on_click=remove_file, args=(ds,))
            st.download_button("Blank template (CSV)", datasets.template_bytes(ds), file_name=f"{ds}_template.csv",
                               mime="text/csv", key=f"tpl_{ds}")
            with st.expander("No file? Photograph or type your records"):
                records_helper(ds)

    # ---- read files and map columns
    data = {}
    for item in gd:
        ds = item["id"]
        if ds not in S.files:
            continue
        name, content = S.files[ds]
        try:
            raw = load_cached(name, content)
        except Exception as e:
            st.error(f"Could not read your {datasets.label(ds).lower()} file ({name}): {e}. Please check it is a valid CSV or Excel file.")
            continue
        guess = datasets.guess(ds, raw)
        m = {}
        for role in datasets.DATASETS[ds]["roles"]:
            v = S.get(f"map_{ds}_{role}_{name}")
            m[role] = guess[role] if v is None else (None if v == NA else v)
        std = datasets.standardize(ds, raw, m)
        data[ds] = {"name": name, "raw": raw, "map": m, "std": std, "prof": profiling.profile(raw, std, m)}

    if data:
        n_idx, n_label = engine.depth(len(data), len(gd))
        ui.meter(n_idx, n_label)
        if len(data) < len(gd):
            ui.note(f"{len(gd) - len(data)} more file(s) would give a fuller picture.")
        problems = [ds for ds, d in data.items() if any(r not in d["std"].columns for r in datasets.DATASETS[ds]["required"])]
        with st.expander("Check how your columns were read", expanded=bool(problems)):
            for ds, d in data.items():
                D = datasets.DATASETS[ds]
                st.markdown(f"**{D['label']}** · {d['name']} · {len(d['raw']):,} rows")
                opts = [NA] + list(d["raw"].columns)
                mc = st.columns(4)
                for i, (role, lab) in enumerate(D["roles"].items()):
                    cur = d["map"].get(role)
                    mc[i % 4].selectbox(lab + (" *" if role in D["required"] else ""), opts,
                                        index=opts.index(cur) if cur in opts else 0, key=f"map_{ds}_{role}_{d['name']}")
            st.caption("Fields marked * are required. Fix any column we guessed wrong.")
    else:
        ui.note("Upload at least one file above to continue.")

    # ---- step 3: question
    ui.step(3, "Choose a question", "Each question shows whether your data is ready for it.")
    qs = engine.question_list(goal)
    checks = {q["id"]: (engine.check(q, data) if data else {"status": "locked", "message": "Add data to unlock.", "missing": []}) for q in qs}
    grid = st.columns(2, gap="medium")
    for i, q in enumerate(qs):
        c = checks[q["id"]]
        with grid[i % 2].container(border=True):
            st.markdown(f"**{q['title']}**")
            st.caption(q["example"])
            label = None
            if c["status"] == "needs_file":
                label = "Needs " + " + ".join(datasets.label(d).lower() for d in c["missing_files"])
            beta = " " + ui.chip("history", "Beta") if q.get("beta") else ""
            st.markdown(ui.status_chip(c["status"], label) + beta, unsafe_allow_html=True)
            sel = S.qid == q["id"]
            st.button("Selected" if sel else "Choose this question", key="q_" + q["id"], type="primary" if sel else "secondary",
                      disabled=not data, on_click=choose, args=(q["id"],), width="stretch")

    if not data:
        return

    # ---- step 4: results
    ui.step(4, "Your results", "")
    qsel = next((q for q in qs if q["id"] == S.qid), None)
    t_rep, t_dq = st.tabs(["Analysis report", "Data quality and collection plan"])
    with t_rep:
        if qsel is None:
            st.info("Choose a question in step 3 to see its report.")
        else:
            c = checks[qsel["id"]]
            if c["status"] != "ready":
                ui.callout(f"<b>This question cannot run yet.</b><br>{html.escape(c['message'])}<br>"
                           "<span class='note'>The Data quality and collection plan tab explains what to add and how.</span>")
            else:
                sig = repr((company, goal, qsel["id"], [(d, v["name"], len(S.files[d][1])) for d, v in data.items()],
                            {d: v["map"] for d, v in data.items()}, bool(cfg and use_ai)))
                key = hashlib.md5(sig.encode()).hexdigest()
                if st.button("Generate report", type="primary"):
                    with st.spinner("Analysing your data..."):
                        S.out = generate(qsel, data, goal, key)
                if S.out and S.out["key"] == key:
                    render_report(S.out)
                else:
                    ui.note("Press Generate report to run this analysis.")
    with t_dq:
        quality_tab(goal, qs, checks, data)


# ------------------------------------------------------------------ how it works
def how_it_works():
    st.markdown("## How this works")
    st.markdown(
        "**1. Choose.** Pick your business type and what you want to improve.  \n"
        "**2. Upload.** Add the files we ask for, in CSV or Excel. If your records are on paper, copy them into the blank template first.  \n"
        "**3. Ask.** Choose a question. Each one tells you if your data is ready for it.  \n"
        "**4. Read.** The report opens with a short summary for decision makers, then the detailed numbers for analysts.")
    c1, c2 = st.columns(2, gap="medium")
    with c1.container(border=True):
        st.markdown("**What is calculated, and what is AI**")
        st.markdown("- Every number is calculated by code (pandas) from your files.\n"
                    "- AI, if switched on, only turns those numbers into plain language.\n"
                    "- Only summary figures are sent to AI, never your raw rows. The exception is a photo you choose to read, which is sent to the AI provider.\n"
                    "- Without an AI key the app still works with built-in wording.")
    with c2.container(border=True):
        st.markdown("**How to read the confidence label**")
        st.markdown("- **High:** clean data with enough rows and history.\n"
                    "- **Medium:** usable, but with a caution (quality, size or history).\n"
                    "- **Low:** treat as a rough guide and improve the data first.")
    st.markdown("### What it covers today")
    st.markdown("**Businesses:** " + ", ".join(c["label"] for c in SC["companies"].values()) + ".  \n"
                "**Goals:** " + ", ".join(g["label"] for g in SC["goals"].values()) + ".  \n"
                "**Files:** sales records, expenses, invoices and payments, current stock, budget, staff hours and bookings or capacity.")
    st.markdown("### Beta questions")
    st.markdown("Questions marked **Beta** are newer. They run on the same safe pandas calculations but have had less real-world testing, "
                "so double-check them against your own records.")
    st.markdown("### Limits to know")
    st.markdown("- Files must be tables (one header row). Photos of ledgers and bills can be read with AI, but handwriting is error-prone, "
                "so you always review the rows before using them.\n"
                "- Forecasts are simple trend-and-season estimates, shown as guides, not promises.\n"
                "- Judgements compare your data with its own history. No industry benchmarks are assumed.")
    with st.container(border=True):
        st.markdown("**Try it without your own data**")
        st.caption("Loads a sample e-commerce sales file. Then open the Analyze tab and choose Online store, then Grow sales.")
        st.button("Load example sales data", on_click=load_example)
        if "sales" in S.files and S.files["sales"][0] == "example_sales.csv":
            st.success("Example data loaded. Go to the Analyze tab.")


ui.banner()
tab_a, tab_h = st.tabs(["Analyze", "How it works"])
with tab_a:
    analyze()
with tab_h:
    how_it_works()
