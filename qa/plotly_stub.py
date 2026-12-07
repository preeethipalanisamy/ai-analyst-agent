"""A strict stand-in for the parts of Plotly this project uses.

It is installed only when real Plotly is missing (for example in a sandbox without internet).
It does not draw anything, but it raises an error for the mistakes that usually break real charts:
a column name that does not exist in the data frame, or x and y lists of different lengths.
With real Plotly installed, run_qa.py uses the real library instead (a stronger test).
"""
import sys
import types
import numpy as np
import pandas as pd


class Obj(types.SimpleNamespace):
    def __getattr__(self, k):
        return None


def _vals(v):
    return None if v is None else list(v)


def _check(df, **cols):
    n = None
    for name, v in cols.items():
        if v is None:
            continue
        if isinstance(v, str):
            if df is None or v not in df.columns:
                raise ValueError(f"px: column '{v}' (for {name}) not found in data frame")
            vals = list(df[v])
        else:
            vals = list(v)
        if name in ("x", "y"):
            n = len(vals) if n is None else n
            if len(vals) != n:
                raise ValueError(f"px: x and y lengths differ ({n} vs {len(vals)})")


class Fig:
    def __init__(self, data=None, layout=None):
        self.data = [data] if isinstance(data, Obj) else list(data or [])
        self.layout = Obj()

    def _add(self, tr):
        self.data.append(tr)
        return self

    def add_bar(self, x=None, y=None, name=None, marker_color=None, **k):
        _check(None, x=x, y=y)
        return self._add(Obj(type="bar", x=_vals(x), y=_vals(y), name=name, orientation=k.get("orientation"), marker=Obj(color=marker_color)))

    def add_scatter(self, x=None, y=None, name=None, mode=None, line=None, **k):
        _check(None, x=x, y=y)
        return self._add(Obj(type="scatter", x=_vals(x), y=_vals(y), name=name, mode=mode, line=Obj(**(line or {}))))

    def add_trace(self, tr, *a, **k):
        return self._add(tr)

    def add_hline(self, *a, **k):
        return self

    def update_layout(self, *a, **k):
        return self

    def update_xaxes(self, *a, **k):
        return self

    def update_yaxes(self, *a, **k):
        return self

    def update_traces(self, *a, marker_color=None, **k):
        for t in self.data:
            if marker_color is not None:
                t.marker = Obj(color=marker_color)
        return self


def _px_xy(kind):
    def f(data_frame=None, x=None, y=None, color=None, orientation=None, **k):
        df = data_frame if isinstance(data_frame, pd.DataFrame) else None
        _check(df, x=x, y=y, color=color)
        xv = list(df[x]) if isinstance(x, str) and df is not None else _vals(x)
        yv = list(df[y]) if isinstance(y, str) and df is not None else _vals(y)
        if color is not None and df is not None:
            traces = []
            for key, g in df.groupby(color):
                traces.append(Obj(type="bar" if kind == "bar" else "scatter", x=list(g[x]), y=list(g[y]), name=str(key), orientation=orientation, marker=Obj(), line=Obj()))
            return Fig(traces)
        return Fig([Obj(type="bar" if kind == "bar" else "scatter", x=xv, y=yv, name=None, orientation=orientation, marker=Obj(), line=Obj())])
    return f


def _pie(data_frame=None, names=None, values=None, **k):
    df = data_frame if isinstance(data_frame, pd.DataFrame) else None
    _check(df, names=names, values=values)
    return Fig([Obj(type="pie")])


def _imshow(img, **k):
    arr = np.asarray(img)
    if arr.ndim < 2:
        raise ValueError("px.imshow needs a 2-D array")
    return Fig([Obj(type="heatmap")])


def _scatter_trace(x=None, y=None, **k):
    _check(None, x=x, y=y)
    return Obj(type="scatter", x=_vals(x), y=_vals(y), name=k.get("name"), mode=k.get("mode"), line=Obj(**(k.get("line") or {})), marker=Obj())


def install():
    px, go, pl = types.ModuleType("plotly.express"), types.ModuleType("plotly.graph_objects"), types.ModuleType("plotly")
    px.bar, px.line, px.pie, px.imshow = _px_xy("bar"), _px_xy("line"), _pie, _imshow
    go.Figure, go.Scatter = Fig, _scatter_trace
    go.Bar = lambda x=None, y=None, **k: Obj(type="bar", x=_vals(x), y=_vals(y), name=k.get("name"), orientation=k.get("orientation"), marker=Obj())
    pl.express, pl.graph_objects = px, go
    sys.modules.update({"plotly": pl, "plotly.express": px, "plotly.graph_objects": go})


def ensure():
    try:
        import plotly  # noqa: F401
        return "real"
    except ImportError:
        install()
        return "strict stub"
