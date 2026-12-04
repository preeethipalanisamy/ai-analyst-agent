"""Visual layer: one stylesheet plus small HTML helpers, so app.py stays about behaviour.

Design notes
  * Palette: warm sand page (#EEE6D4), cream cards (#FBF7EC), deep teal for actions and the
    header band, amber for "needs data", rust for problems. Charts use the same colours.
  * Type: Newsreader (serif) for headings, IBM Plex Sans for body. Loaded from Google Fonts;
    system fonts are the fallback.
  * Fonts are set on text elements only (not every span) so Streamlit's icon font keeps working.
"""
import html
import streamlit as st

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=Newsreader:opsz,wght@6..72,500;6..72,600&display=swap');
:root{
  --bg:#EEE6D4; --card:#FBF7EC; --card2:#F4EDDC; --line:#D3C7AA; --ink:#1F2A24; --muted:#5E6A60;
  --teal:#0F5C5A; --deep:#0E3B3A; --teal-soft:#DCEBE5; --amber:#8A5A0B; --amber-soft:#F6E7C1;
  --rust:#B5452B; --rust-soft:#F3D9CF; --indigo:#3F4A8A; --indigo-soft:#E4E6F3;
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
.stApp h2{font-size:1.7rem;} .stApp h3{font-size:1.35rem;} .stApp h4{font-size:1.15rem;}
.block-container{max-width:1120px; padding-top:1.6rem; padding-bottom:4rem;}
[data-testid="stHeader"]{background:transparent;}
#MainMenu, footer{visibility:hidden;}
hr{border-color:var(--line);}
[data-testid="stSidebar"]{background:var(--card2); border-right:1px solid var(--line);}

/* brand + banner */
.brand{font-family:'Newsreader',Georgia,serif; font-size:1.3rem; font-weight:600; color:var(--ink);
  display:flex; align-items:center; gap:.55rem;}
.brand-mark{width:26px; height:26px; border-radius:6px; background:#F3C969; display:inline-block; position:relative;}
.brand-mark::before{content:""; position:absolute; left:6px; bottom:6px; width:4px; height:8px; background:var(--deep); border-radius:1px;}
.brand-mark::after{content:""; position:absolute; left:12px; bottom:6px; width:4px; height:13px; background:var(--deep); border-radius:1px;
  box-shadow:6px 4px 0 var(--deep);}
.banner{background:linear-gradient(135deg,#0E3B3A 0%,#0F5C5A 100%); color:#F6F0E0; border-radius:16px;
  padding:1.6rem 2rem 1.7rem; margin-bottom:1.2rem;}
.banner .brand{color:#FBF7EC; margin-bottom:1.1rem;}
.stApp .banner h1{color:#FBF7EC; font-size:clamp(1.7rem,4vw,2.5rem); line-height:1.12; margin:0 0 .6rem; max-width:20ch;}
.banner p{color:#CFE0D8; max-width:62ch; margin:0; line-height:1.55;}

/* steps */
.step{display:flex; gap:.75rem; align-items:center; margin:2rem 0 .7rem;}
.step-n{min-width:30px; height:30px; border-radius:50%; background:var(--teal); color:#FBF7EC; display:flex;
  align-items:center; justify-content:center; font-weight:600; font-size:.92rem;}
.step-t{font-family:'Newsreader',Georgia,serif; font-size:1.4rem; font-weight:600; line-height:1.15;}
.step-s{color:var(--muted); font-size:.92rem; margin-top:.1rem;}
.eyebrow{text-transform:uppercase; letter-spacing:.09em; font-size:.72rem; color:var(--muted); font-weight:600; margin:1.2rem 0 .4rem;}

/* cards and widgets */
[data-testid="stVerticalBlockBorderWrapper"]{background:var(--card); border-radius:12px;}
[data-testid="stMetric"]{background:var(--card); border:1px solid var(--line); border-radius:10px; padding:.9rem 1.1rem;}
[data-testid="stMetricLabel"]{color:var(--muted);}
[data-testid="stMetricValue"]{font-weight:600; font-variant-numeric:tabular-nums;}
[data-testid="stExpander"]{background:var(--card); border:1px solid var(--line); border-radius:10px;}
[data-testid="stFileUploader"] section{background:var(--card2); border:1px dashed #B9AC8C; border-radius:10px;}
.stTabs [data-baseweb="tab-list"]{gap:.4rem; border-bottom:1px solid var(--line); overflow-x:auto;}
.stTabs [data-baseweb="tab"]{height:2.8rem; padding:0 .9rem; color:var(--muted); font-weight:500; white-space:nowrap;}
.stTabs [aria-selected="true"]{color:var(--teal);}
.stTabs [data-baseweb="tab-highlight"]{background:var(--teal); height:3px;}
.stButton > button, .stDownloadButton > button{border-radius:8px; border:1px solid var(--line); background:var(--card);
  color:var(--ink); font-weight:500; padding:.5rem .9rem; min-height:2.6rem; transition:border-color .15s, background .15s;}
.stButton > button:hover, .stDownloadButton > button:hover{border-color:var(--teal); color:var(--teal); background:var(--teal-soft);}
.stButton > button[kind="primary"]{background:var(--teal); border-color:var(--teal); color:#fff;}
.stButton > button[kind="primary"]:hover{background:var(--deep); border-color:var(--deep); color:#fff;}
.stButton > button:focus-visible{outline:3px solid #7FB8B4; outline-offset:2px;}
.stButton > button:disabled{opacity:.5;}

/* chips */
.chip{display:inline-block; padding:.12rem .6rem; border-radius:999px; font-size:.78rem; font-weight:600; white-space:nowrap;}
.chip-ready{background:var(--teal-soft); color:var(--teal);}
.chip-data{background:var(--amber-soft); color:var(--amber);}
.chip-history{background:var(--indigo-soft); color:var(--indigo);}
.chip-off{background:#E3DCC8; color:var(--muted);}
.chip-bad{background:var(--rust-soft); color:var(--rust);}

/* report pieces */
.headline{background:var(--teal-soft); border:1px solid #B5D2C8; border-radius:12px; padding:1.1rem 1.3rem;
  font-family:'Newsreader',Georgia,serif; font-size:1.4rem; line-height:1.35; font-weight:500; margin:.2rem 0 1rem;}
.finding{background:var(--card); border:1px solid var(--line); border-left:4px solid var(--teal); border-radius:10px;
  padding:.85rem 1rem; line-height:1.45; font-size:.96rem; margin-bottom:.8rem;}
.meter{display:flex; gap:6px; margin:.5rem 0 .3rem;}
.meter span{flex:1; height:8px; border-radius:4px; background:#DDD2B8;}
.meter span.on{background:var(--teal);}
.note{color:var(--muted); font-size:.88rem;}
.callout{background:var(--card2); border:1px solid var(--line); border-radius:12px; padding:1rem 1.2rem; line-height:1.55;}
.q-meta{display:flex; gap:.5rem; flex-wrap:wrap; align-items:center; margin:.2rem 0 .8rem;}

@media (max-width:640px){
  .block-container{padding-left:1rem; padding-right:1rem; padding-top:1rem;}
  .banner{padding:1.2rem 1.2rem 1.3rem;}
  .headline{font-size:1.2rem;}
}
@media (prefers-reduced-motion:reduce){ *{transition:none !important;} }
</style>
"""

STATUS = {
    "ready": ("chip-ready", "Ready"),
    "needs_file": ("chip-data", "Needs a file"),
    "needs_data": ("chip-data", "Needs more columns"),
    "needs_history": ("chip-history", "Needs more history"),
    "locked": ("chip-off", "Add data to unlock"),
}


def inject():
    st.markdown(CSS, unsafe_allow_html=True)


def chip(kind, text):
    return f'<span class="chip chip-{kind}">{html.escape(text)}</span>'


def status_chip(status, text=None):
    cls, default = STATUS[status]
    return f'<span class="chip {cls}">{html.escape(text or default)}</span>'


def brand():
    st.markdown('<div class="brand"><span class="brand-mark"></span>Business Analyst</div>', unsafe_allow_html=True)


def banner():
    st.markdown(
        '<div class="banner"><div class="brand"><span class="brand-mark"></span>Business Analyst</div>'
        '<h1>Turn your business records into decisions.</h1>'
        '<p>Choose your business and what you want to improve. We check your data, run the numbers, '
        'explain the result in plain language, and tell you what to collect next.</p></div>',
        unsafe_allow_html=True)


def step(n, title, sub=""):
    st.markdown(f'<div class="step"><div class="step-n">{n}</div><div><div class="step-t">{html.escape(title)}</div>'
                f'<div class="step-s">{html.escape(sub)}</div></div></div>', unsafe_allow_html=True)


def eyebrow(text):
    st.markdown(f'<div class="eyebrow">{html.escape(text)}</div>', unsafe_allow_html=True)


def headline(text):
    st.markdown(f'<div class="headline">{html.escape(text)}</div>', unsafe_allow_html=True)


def finding(text):
    st.markdown(f'<div class="finding">{html.escape(text)}</div>', unsafe_allow_html=True)


def meter(level_idx, label):
    spans = "".join(f'<span class="{"on" if i < level_idx else ""}"></span>' for i in range(3))
    st.markdown(f'<div class="meter">{spans}</div><div class="note">Analysis depth: <b>{html.escape(label)}</b></div>',
                unsafe_allow_html=True)


def callout(text_html):
    st.markdown(f'<div class="callout">{text_html}</div>', unsafe_allow_html=True)


def note(text):
    st.markdown(f'<div class="note">{html.escape(text)}</div>', unsafe_allow_html=True)
