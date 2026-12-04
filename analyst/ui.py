"""Visual layer: one stylesheet plus small HTML helpers, so app.py stays about behaviour.

Design notes
  * Palette: ledger paper (#F6F7F4), ink (#17211B), deep teal (#0F5C5A) for actions,
    amber for "needs data" and rust for "problem".  Charts use the same colours.
  * Type: Newsreader (serif) for headings, IBM Plex Sans for everything else.  Fonts load
    from Google Fonts; if blocked, the system fallbacks are used.
  * Fonts are applied to text elements only (not to every span) so Streamlit's icon font keeps working.
"""
import html
import streamlit as st

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=Newsreader:opsz,wght@6..72,500;6..72,600&display=swap');
:root{
  --ink:#17211B; --muted:#5B6860; --line:#DCE1D8; --paper:#F6F7F4; --card:#FFFFFF;
  --teal:#0F5C5A; --teal-soft:#E3EFEC; --amber:#8A5A0B; --amber-soft:#FBF1DC;
  --rust:#B5452B; --rust-soft:#F8E6E0;
}
.stApp, .stApp p, .stApp li, .stApp label, .stApp button, .stApp input, .stApp textarea,
.stApp [data-testid="stMarkdownContainer"], .stApp [data-testid="stCaptionContainer"],
.stApp [data-testid="stMetricLabel"], .stApp [data-testid="stMetricValue"]{
  font-family:'IBM Plex Sans', system-ui, -apple-system, 'Segoe UI', sans-serif;
}
.stApp h1, .stApp h2, .stApp h3, .stApp h4{
  font-family:'Newsreader', Georgia, 'Times New Roman', serif !important;
  font-weight:600; letter-spacing:-0.01em; color:var(--ink);
}
.stApp h2{font-size:1.65rem;} .stApp h3{font-size:1.3rem;} .stApp h4{font-size:1.15rem;}

/* page frame */
.block-container{max-width:1120px; padding-top:2.2rem; padding-bottom:4rem;}
[data-testid="stHeader"]{background:transparent;}
#MainMenu, footer{visibility:hidden;}
hr{border-color:var(--line);}

/* sidebar */
[data-testid="stSidebar"]{background:var(--card); border-right:1px solid var(--line);}
[data-testid="stSidebar"] .block-container{padding-top:1.5rem;}

/* brand + top bar */
.brand{font-family:'Newsreader',Georgia,serif; font-size:1.35rem; font-weight:600; color:var(--ink);
  display:flex; align-items:center; gap:.55rem;}
.brand-mark{width:26px; height:26px; border-radius:6px; background:var(--teal); display:inline-block; position:relative;}
.brand-mark::before{content:""; position:absolute; left:6px; bottom:6px; width:4px; height:8px; background:#fff; border-radius:1px;}
.brand-mark::after{content:""; position:absolute; left:12px; bottom:6px; width:4px; height:13px; background:#fff; border-radius:1px;
  box-shadow:6px 4px 0 #fff;}
.topbar{display:flex; justify-content:space-between; align-items:center; gap:1rem; flex-wrap:wrap;
  padding-bottom:1rem; margin-bottom:1.2rem; border-bottom:1px solid var(--line);}
.topbar .meta{color:var(--muted); font-size:.9rem;}

/* hero */
.hero{padding:2.2rem 0 1.4rem;}
.hero h1{font-size:clamp(2rem, 5.2vw, 3.4rem); line-height:1.08; margin:0 0 1rem; max-width:17ch;}
.hero p{font-size:1.08rem; line-height:1.6; color:var(--muted); max-width:62ch; margin:0;}
.points{display:grid; grid-template-columns:repeat(auto-fit,minmax(230px,1fr)); gap:1.4rem; margin:1.6rem 0 2.2rem;}
.point{border-left:3px solid var(--teal); padding:.1rem 0 .1rem .9rem;}
.point b{display:block; font-size:1rem; margin-bottom:.25rem;}
.point span{color:var(--muted); font-size:.93rem; line-height:1.5;}

/* cards */
[data-testid="stVerticalBlockBorderWrapper"]{background:var(--card); border-radius:10px;}
[data-testid="stMetric"]{background:var(--card); border:1px solid var(--line); border-radius:10px; padding:.9rem 1.1rem;}
[data-testid="stMetricLabel"]{color:var(--muted);}
[data-testid="stMetricValue"]{font-weight:600; font-variant-numeric:tabular-nums;}
[data-testid="stExpander"]{background:var(--card); border:1px solid var(--line); border-radius:10px;}
[data-testid="stExpander"] summary{font-weight:500;}

/* tabs */
.stTabs [data-baseweb="tab-list"]{gap:.4rem; border-bottom:1px solid var(--line); overflow-x:auto;}
.stTabs [data-baseweb="tab"]{height:2.8rem; padding:0 .9rem; color:var(--muted); font-weight:500; white-space:nowrap;}
.stTabs [aria-selected="true"]{color:var(--teal);}
.stTabs [data-baseweb="tab-highlight"]{background:var(--teal); height:3px;}

/* buttons */
.stButton > button, .stDownloadButton > button{border-radius:8px; border:1px solid var(--line); background:var(--card);
  color:var(--ink); font-weight:500; padding:.5rem .9rem; min-height:2.6rem; transition:border-color .15s, background .15s;}
.stButton > button:hover, .stDownloadButton > button:hover{border-color:var(--teal); color:var(--teal); background:var(--teal-soft);}
.stButton > button[kind="primary"]{background:var(--teal); border-color:var(--teal); color:#fff;}
.stButton > button[kind="primary"]:hover{background:#0B4745; border-color:#0B4745; color:#fff;}
.stButton > button:focus-visible{outline:3px solid #7FB8B4; outline-offset:2px;}

/* inputs */
.stTextInput input{border-radius:8px; padding:.7rem .9rem; font-size:1rem;}

/* status chips */
.chip{display:inline-block; padding:.12rem .6rem; border-radius:999px; font-size:.78rem; font-weight:600; white-space:nowrap;}
.chip-ready{background:var(--teal-soft); color:var(--teal);}
.chip-data{background:var(--amber-soft); color:var(--amber);}
.chip-history{background:#EEF0F7; color:#3F4A8A;}
.chip-off{background:#ECEEEA; color:var(--muted);}
.chip-bad{background:var(--rust-soft); color:var(--rust);}

/* answer card */
.q-label{color:var(--muted); font-size:.85rem; margin-bottom:.15rem;}
.q-text{font-family:'Newsreader',Georgia,serif; font-size:1.5rem; font-weight:600; line-height:1.25; margin:0 0 .6rem;}
.note{color:var(--muted); font-size:.88rem;}

@media (max-width:640px){
  .block-container{padding-left:1rem; padding-right:1rem; padding-top:1.2rem;}
  .hero{padding-top:1rem;}
  .q-text{font-size:1.3rem;}
}
@media (prefers-reduced-motion:reduce){ *{transition:none !important;} }
</style>
"""

STATUS = {
    "ready": ("chip-ready", "Ready"),
    "needs_data": ("chip-data", "Needs data"),
    "needs_history": ("chip-history", "Needs more history"),
}


def inject():
    st.markdown(CSS, unsafe_allow_html=True)


def chip(kind, text):
    return f'<span class="chip chip-{kind}">{html.escape(text)}</span>'


def status_chip(status):
    cls, text = STATUS[status]
    return f'<span class="chip {cls}">{text}</span>'


def brand():
    st.markdown('<div class="brand"><span class="brand-mark"></span>AI Analyst</div>', unsafe_allow_html=True)


def topbar(dataset_name, rows, span_text):
    bits = " &nbsp;·&nbsp; ".join(x for x in [f"{rows:,} rows", span_text] if x)
    st.markdown(f'<div class="topbar"><div class="brand"><span class="brand-mark"></span>AI Analyst</div>'
                f'<div class="meta"><b>{html.escape(dataset_name)}</b> &nbsp;·&nbsp; {bits}</div></div>',
                unsafe_allow_html=True)


def hero():
    st.markdown(
        '<div class="hero"><div class="brand" style="margin-bottom:1.6rem"><span class="brand-mark"></span>AI Analyst</div>'
        '<h1>Ask your sales data. Know what it can\'t tell you yet.</h1>'
        '<p>Upload a CSV or Excel file of orders and ask business questions in plain English. '
        'Every number is calculated with pandas, and AI only explains the result. '
        'When your data falls short, you get what to collect, how to collect it, and when to come back.</p></div>'
        '<div class="points">'
        '<div class="point"><b>Real calculations</b><span>Figures come from your data, never from a language model\'s guess.</span></div>'
        '<div class="point"><b>Honest about gaps</b><span>Each question is checked against your columns and history before it runs.</span></div>'
        '<div class="point"><b>Private by design</b><span>Only summary facts reach the AI. Raw rows and customer tables stay in the app.</span></div>'
        '</div>', unsafe_allow_html=True)


def question_header(q):
    st.markdown(f'<div class="q-label">Your question</div><div class="q-text">{html.escape(q)}</div>',
                unsafe_allow_html=True)


def note(text):
    st.markdown(f'<div class="note">{html.escape(text)}</div>', unsafe_allow_html=True)
