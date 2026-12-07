"""A stand-in for Streamlit so app.py can be run end to end without a browser.

It does not draw anything. It lets the script run top to bottom with chosen dropdown values, uploaded files and
button presses, so wiring mistakes (wrong names, bad state handling, crashes) show up as Python errors.
"""
import sys
import types
from unittest.mock import MagicMock


class SS(dict):
    __getattr__ = lambda s, k: s.get(k)
    __setattr__ = dict.__setitem__


def run_app(root, script, files, qid, clicks=("Generate report",)):
    for m in [k for k in sys.modules if k.startswith("analyst") or k == "streamlit"]:
        sys.modules.pop(m, None)
    st = types.ModuleType("streamlit")
    st.session_state = SS()
    st.session_state["files"] = dict(files)
    st.session_state["qid"] = qid

    class Col:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def __getattr__(self, n): return getattr(st, n)

    st.set_page_config = lambda **k: None
    st.cache_data = lambda *a, **k: (lambda f: f)
    st.selectbox = lambda label, options=None, index=0, key=None, **k: script.get(key) if key in script else (None if index is None else (options[index] if options else None))
    st.toggle = lambda *a, **k: False
    st.radio = lambda label, options, key=None, **k: script.get(key, options[0])
    st.data_editor = lambda df, **k: df
    st.file_uploader = lambda *a, **k: None
    st.button = lambda label, **k: label in clicks
    st.download_button = lambda *a, **k: None
    st.rerun = lambda: None
    st.columns = lambda spec, **k: [Col() for _ in range(spec if isinstance(spec, int) else len(spec))]
    st.tabs = lambda labels: [Col() for _ in labels]
    for n in ("container", "expander", "spinner", "sidebar"):
        setattr(st, n, MagicMock())
    for n in ("markdown", "caption", "write", "info", "warning", "error", "success", "divider", "dataframe", "plotly_chart", "progress", "metric", "stop"):
        setattr(st, n, lambda *a, **k: None)
    sys.modules["streamlit"] = st
    sys.path.insert(0, str(root))
    import analyst.llm as llm
    llm.get_config = lambda: None
    exec(compile((root / "app.py").read_text(encoding="utf-8"), "app.py", "exec"), {"__name__": "__main__"})
    return st.session_state
