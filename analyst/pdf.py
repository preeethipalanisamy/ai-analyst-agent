"""PDF export of one generated report (summary first, then detail).

Charts are redrawn with matplotlib from the Plotly figure's data (bar and line traces), so no
browser or extra system tools are needed. Chart types that cannot be redrawn (such as heatmaps)
are skipped and the PDF says so. Text uses DejaVu Sans, which covers Latin, Greek and Cyrillic;
names written in other scripts (for example Tamil) may not display in the PDF, but the
Markdown download keeps them.
"""
import io
import os
from datetime import date
from xml.sax.saxutils import escape

TEAL, DEEP, SAND, CREAM, LINE, INK, MUTED = "#0F5C5A", "#0E3B3A", "#EEE6D4", "#FBF7EC", "#D3C7AA", "#1F2A24", "#5E6A60"
PALETTE = [TEAL, "#B5452B", "#C9962B", "#3F4A8A", "#7B867F"]


def _fonts():
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    try:
        import matplotlib
        d = os.path.join(matplotlib.get_data_path(), "fonts", "ttf")
        pdfmetrics.registerFont(TTFont("DV", os.path.join(d, "DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont("DV-B", os.path.join(d, "DejaVuSans-Bold.ttf")))
        pdfmetrics.registerFontFamily("DV", normal="DV", bold="DV-B", italic="DV", boldItalic="DV-B")
        return "DV", "DV-B"
    except Exception:
        return "Helvetica", "Helvetica-Bold"


def _get(obj, *path, default=None):
    for p in path:
        obj = getattr(obj, p, None)
        if obj is None:
            return default
    return obj


def _label(v):
    if hasattr(v, "strftime"):
        return v.strftime("%d %b %Y")
    return str(v)


def chart_png(fig):
    """PNG bytes for a Plotly bar/line figure, or None if it cannot be redrawn."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    traces = [t for t in getattr(fig, "data", []) if getattr(t, "type", None) in ("bar", "scatter")]
    if not traces:
        return None
    f, ax = plt.subplots(figsize=(7, 3.2), dpi=150)
    f.patch.set_facecolor(CREAM)
    ax.set_facecolor(CREAM)
    bars = [t for t in traces if t.type == "bar"]
    horizontal = bool(bars) and _get(bars[0], "orientation") == "h"
    labels, handles = None, False
    for i, t in enumerate(traces):
        x, y = list(t.x if t.x is not None else []), list(t.y if t.y is not None else [])
        if not len(x) or not len(y):
            continue
        name = _get(t, "name")
        if t.type == "bar":
            cat, val = (y, x) if horizontal else (x, y)
            labels = [_label(c) for c in cat]
            pos = np.arange(len(cat))
            color = _get(t, "marker", "color", default=PALETTE[i % len(PALETTE)])
            if isinstance(color, (list, tuple)) and len(color) != len(val):
                color = color[0]
            w = 0.8 / max(len(bars), 1)
            off = (bars.index(t) - (len(bars) - 1) / 2) * w
            if horizontal:
                ax.barh(pos + off, [float(v) for v in val], height=w, color=color, label=name)
                ax.set_yticks(pos)
                ax.set_yticklabels(labels, fontsize=7)
            else:
                ax.bar(pos + off, [float(v) for v in val], width=w, color=color, label=name)
                ax.set_xticks(pos)
                ax.set_xticklabels(labels, fontsize=7, rotation=30 if len(labels) > 6 else 0, ha="right" if len(labels) > 6 else "center")
        else:
            labs = [_label(c) for c in x]
            pos = np.arange(len(x)) if not labels or len(labs) != len(labels) else np.arange(len(labels))
            color = _get(t, "line", "color", default=PALETTE[i % len(PALETTE)])
            ax.plot(pos, [float(v) for v in y], color=color, linewidth=2, marker="o" if len(x) <= 24 else None, markersize=3, label=name)
            if not bars:
                step = max(1, len(labs) // 8)
                ax.set_xticks(pos[::step])
                ax.set_xticklabels(labs[::step], fontsize=7, rotation=30, ha="right")
        handles = handles or bool(name)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(LINE)
    ax.tick_params(colors=MUTED, labelsize=7)
    ax.grid(axis="x" if horizontal else "y", color="#DDD3BC", linewidth=0.6)
    ax.set_axisbelow(True)
    if handles and len(traces) > 1:
        ax.legend(fontsize=7, frameon=False)
    f.tight_layout()
    buf = io.BytesIO()
    f.savefig(buf, format="png", facecolor=f.get_facecolor())
    plt.close(f)
    return buf.getvalue()


def _fmt(v):
    try:
        import pandas as pd
        if pd.isna(v):
            return ""
    except Exception:
        pass
    if hasattr(v, "strftime"):
        return v.strftime("%d %b %Y")
    if isinstance(v, float):
        return f"{int(v):,}" if v.is_integer() else f"{v:,.2f}"
    if isinstance(v, int):
        return f"{v:,}"
    return str(v)


def build_pdf(out):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    reg, bold = _fonts()
    q, summ, conf = out["q"], out["summary"], out["confidence"]
    H = lambda c: colors.HexColor(c)
    s = lambda name, **k: ParagraphStyle(name, fontName=k.pop("fontName", reg), **k)
    body = s("body", fontSize=9.5, leading=13.5, textColor=H(INK))
    small = s("small", fontSize=8, leading=11, textColor=H(MUTED))
    cell = s("cell", fontSize=7.5, leading=9.5, textColor=H(INK))
    head = s("head", fontSize=7.5, leading=9.5, fontName=bold, textColor=colors.white)
    title = s("title", fontName=bold, fontSize=19, leading=23, textColor=H(DEEP), spaceAfter=3)
    h2 = s("h2", fontName=bold, fontSize=12, leading=15, textColor=H(DEEP), spaceBefore=12, spaceAfter=5)
    h3 = s("h3", fontName=bold, fontSize=10.5, leading=13, textColor=H(INK), spaceBefore=8, spaceAfter=3)
    eyebrow = s("eyebrow", fontName=bold, fontSize=7.5, leading=10, textColor=H(MUTED), spaceBefore=10, spaceAfter=3)
    headline = s("headline", fontName=bold, fontSize=12.5, leading=17, textColor=H(DEEP))
    bullet = s("bullet", fontSize=9.5, leading=13.5, leftIndent=11, bulletIndent=0, textColor=H(INK))
    P = lambda t, st=body: Paragraph(escape(str(t)), st)
    B = lambda items: [Paragraph(escape(str(i)), bullet, bulletText="•") for i in items]

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont(reg, 7.5)
        canvas.setFillColor(H(MUTED))
        canvas.drawString(18 * mm, 10 * mm, "Business Analyst  |  numbers calculated with pandas from your data")
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
        canvas.restoreState()

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=18 * mm,
                            title=q["title"], author="Business Analyst")
    W = A4[0] - 36 * mm

    def table(df):
        df = df.head(15)
        cols = list(df.columns)[:8]
        rows = [[Paragraph(escape(str(c)), head) for c in cols]]
        rows += [[Paragraph(escape(_fmt(v)), cell) for v in r] for r in df[cols].itertuples(index=False)]
        t = Table(rows, colWidths=[W / len(cols)] * len(cols), repeatRows=1)
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), H(TEAL)), ("GRID", (0, 0), (-1, -1), 0.25, H(LINE)),
                               ("ROWBACKGROUNDS", (0, 1), (-1, -1), [H(CREAM), H("#F4EDDC")]), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                               ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
        return t

    def chart(fig):
        try:
            png = chart_png(fig)
        except Exception:
            png = None
        if png is None:
            return P("This chart type is shown in the app only.", small)
        return Image(io.BytesIO(png), width=W, height=W * 3.2 / 7)

    meta = f"Generated {date.today():%d %b %Y}  |  Data used: {', '.join(out['datasets_used'])}" + (f"  |  Period: {out['period']}" if out["period"] else "")
    story = [P(q["title"], title), P(meta, small), Spacer(1, 4 * mm), P("SUMMARY FOR DECISION MAKERS", eyebrow)]
    box = Table([[Paragraph(escape(summ["headline"]), headline)]], colWidths=[W])
    box.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), H("#DCEBE5")), ("BOX", (0, 0), (-1, -1), 0.6, H("#B5D2C8")),
                             ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                             ("TOPPADDING", (0, 0), (-1, -1), 9), ("BOTTOMPADDING", (0, 0), (-1, -1), 9)]))
    story += [box, Spacer(1, 3 * mm)]
    if summ["findings"][1:]:
        story += [P("Key findings", h3)] + B(summ["findings"][1:])
    main = next((r for r in out["results"] if r["chart"] is not None), None)
    if main:
        story += [Spacer(1, 3 * mm), chart(main["chart"])]
    if out.get("narrative"):
        story += [P("In plain language", h3)] + [P(line, body) for line in out["narrative"].replace("**", "").split("\n") if line.strip()]
    if summ["actions"]:
        story += [P("Recommended next steps", h3)] + B(summ["actions"])
    story += [P("How much to trust this", h3), P(f"Confidence: {conf['level']}", body)] + B(conf["reasons"])

    story += [Spacer(1, 4 * mm), P("DETAILED ANALYSIS FOR ANALYSTS", eyebrow)]
    for r in out["results"]:
        block = [P(r["title"], h2)]
        if r["chart"] is not None and r is not main:
            block.append(chart(r["chart"]))
        story += [KeepTogether(block)]
        if r.get("table") is not None and len(r["table"]):
            story += [Spacer(1, 2 * mm), table(r["table"])]
        for ttl, t in r.get("extra_tables", []):
            story += [P(ttl, h3), table(t)]
        if r["facts"]:
            story += [P("Key numbers", h3)] + B(r["facts"])
        if r.get("notes"):
            story += [P("Assumptions", h3)] + B(r["notes"])
    if out["missing"]:
        story += [P("Not available with your current data", h2)] + B(out["missing"])
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()
