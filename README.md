# 📊 Business Analyst

A guided analyst for small and mid-size businesses. The user **chooses a business type and a goal, uploads the files we ask for, picks a question, and gets a two-layer report**: a plain-language summary for decision makers on top, detailed numbers below for analysts. A second section checks **data quality** and explains **what to collect and maintain** to get better answers.

> Institute project built with AI assistance. All demo data is **synthetic**.

## The flow (version 2)

1. **Business type + goal** (dropdowns): 12 business types, 10 goals. See `analyst/scope.yaml`.
2. **Add data**: each goal lists the files it needs (sales, expenses, invoices, stock). Upload at least one; more files give a deeper analysis. Blank templates can be downloaded for businesses that keep paper records.
3. **Choose a question**: each card shows if the data is ready.
4. **Results**: *Analysis report* (summary, findings, next steps, confidence, then detail) and *Data quality and collection plan*.
5. A separate **How it works** tab explains the app and loads example data.

To add a business type, goal or question, edit `analyst/scope.yaml`. A brand-new analysis also needs one function in `analyst/analyses.py` (sales only) or `analyst/extra.py` (multi-file).

Release 2 added: 6 more business types, 4 more goals (costs, team, capacity, planning), 3 more file types (budget, staff hours, bookings/capacity) and 6 new analyses (vendor spend, budget vs actual, team productivity, capacity use, break-even, 3-month scenarios). New analyses are marked **Beta** in the app until tested on real business data.

Release 3 added: **PDF export** of every report (`analyst/pdf.py`, charts redrawn with matplotlib) and **paper-record intake** (`analyst/intake.py`): photograph a ledger or bill and let AI read it into an editable table, or type rows into a grid. Everything read from a photo must be reviewed and confirmed before use. Photos are sent to the AI provider (Gemini, or Groq's vision model, set with `GROQ_VISION_MODEL` if you need to change it). Model names change over time, so update them in Secrets if a provider retires one.

Modules: `engine.py` (readiness, running, confidence), `datasets.py` (file types, column guessing, templates), `extra.py` (expenses, profit, receivables, stock analyses), `scope.yaml`.

---

# Original design notes (still true)

## Why it's built this way

| Design choice | Reason |
|---|---|
| **Question catalog** (`analyst/catalog.yaml`): 24 question types + 6 decision plans, planned up front | "Answer anything" fails in practice. A catalog defines the scope, the data each question needs, and the analysis behind it. |
| **pandas computes every number; the AI only explains** | Language models can invent figures. Here the numbers are always real calculations. |
| **Readiness engine** | Checks every question against your data and returns *what to collect, how, and when to return*. Most tools skip this step. |
| **Works offline; AI is optional** | Free-tier APIs have limits. Without a key the app still runs fully; a free key adds smarter matching and nicer wording. |
| **Privacy** | Only summary facts (never raw rows) are sent to the AI; customer-level tables are excluded. |

## How it works

```mermaid
flowchart LR
  A[Upload CSV/Excel] --> B[Profile and column mapping]
  B --> C[Readiness check per question]
  Q[User question] --> R[Router: AI or keywords]
  R --> D[Catalog entry or decision plan]
  C --> D
  D -->|ready| E[pandas analysis + chart]
  D -->|not ready| F[What to collect / when to return]
  E --> G[Explanation: AI or built-in text]
```

* **Decision questions** (e.g. "Help me plan marketing") run several analyses together (channel revenue, margin, seasonality...) and then recommend actions that cite those numbers.
* **Honest declines:** unmatched questions are never guessed; the app offers the closest catalog questions.

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```
Pick a demo dataset on the start page, or upload your own file. No API key is needed.

## Deploy free (Streamlit Community Cloud)

1. Push this folder to a **public GitHub repo** (see `data/` and `.streamlit/secrets.toml.example` are included; the real `secrets.toml` is git-ignored).
2. Go to https://share.streamlit.io → *Create app* → choose the repo, branch `main`, main file `app.py`.
3. *(Optional)* In **App settings → Secrets**, add `GEMINI_API_KEY = "..."` (free key from https://aistudio.google.com/apikey) or `GROQ_API_KEY`. See `.streamlit/secrets.toml.example`.
4. Deploy. Share the URL.

## Project structure

```
app.py                  Streamlit interface (landing page + 5 tabs)
analyst/ui.py           Theme: stylesheet (CSS) and small HTML helpers
analyst/catalog.yaml    The question catalog (scope of the project)
analyst/analyses.py     One tested pandas function per question
analyst/readiness.py    Data-readiness rules and collection plan
analyst/mapping.py      Detects what each column means
analyst/profiling.py    Data health check
analyst/router.py       Question -> catalog entry (AI or keywords)
analyst/llm.py          Optional Gemini / Groq calls
analyst/report.py       Downloadable Markdown report
make_sample_data.py     Generates the synthetic demo data
evaluate.py             Router accuracy evaluation
tests/test_core.py      Automated tests (pytest)
```

## Interface design

* Landing page explains the product, then lets you pick a demo or upload a file; the sidebar offers **Switch dataset**.
* Theme lives in `.streamlit/config.toml` (colours, radius) and `analyst/ui.py` (fonts, cards, tabs, status chips). Charts share the same palette (set in `analyst/analyses.py`).
* Fonts (Newsreader, IBM Plex Sans) load from Google Fonts; if blocked, system fonts are used.
* Layout works on phone screens: columns stack and tabs scroll sideways.

## Testing and evaluation

* `python -m pytest tests` → 10 tests: every question runs on the sample data, numbers match direct pandas calculations, planted patterns (a loss-making product, a bundle pair, a December peak) are found, readiness advice appears on the sparse dataset.
* `python evaluate.py` → router accuracy. Honest reading of the results:
  * 47/47 on the set used while tuning keywords (this is **not** a fair estimate).
  * **33% correct on 12 unseen questions with offline matching, but 0 confidently wrong:** it declines and offers the closest options rather than guessing. Offline matching is a safety net; the **AI router is meant for varied wording**.

## Known limitations (be upfront about these)

* The live AI path (Gemini/Groq) was tested with mocked responses only. After adding a key, ask a few paraphrased questions to confirm it works. Model names change, so `GEMINI_MODEL` / `GROQ_MODEL` can be overridden in secrets. If the call fails, the app falls back to offline mode.
* Handles one flat table (CSV/Excel). No live database connections yet.
* Forecast is a simple trend + seasonality baseline, not a full model.
* Margin = (revenue − cost) / revenue; ad spend is not in the data, so true channel ROI is not computed.
* Free-tier API limits and Streamlit's free resources can change.

## Ideas for later (your own upgrades)

Add new catalog questions (one YAML entry + one function), join multiple tables, add ad-spend data for true channel ROI, an A/B-test calculator, saved sessions, a stronger forecasting model.
