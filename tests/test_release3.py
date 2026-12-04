"""Tests for PDF export and paper-record intake."""
import io
import types
import pandas as pd
from analyst import intake, llm, pdf


def _out():
    T = types.SimpleNamespace
    fig = T(data=[T(type="bar", x=["Jan", "Feb"], y=[5, 7], name="Revenue", orientation=None, marker=T(color="#0F5C5A"))])
    tbl = pd.DataFrame({"Month": ["Jan", "Feb"], "Revenue": [5.0, 7.5]})
    return {"q": {"title": "Test <report> & more"},
            "summary": {"headline": "Revenue grew.", "findings": ["Revenue grew.", "Feb was best."], "actions": ["Repeat Feb."]},
            "confidence": {"level": "High", "reasons": ["Clean data."]}, "datasets_used": ["Sales records"], "period": "Jan to Feb",
            "results": [{"title": "Revenue", "chart": fig, "table": tbl, "facts": ["5 then 7.5"], "notes": ["note"]}],
            "missing": [], "narrative": None}


def test_pdf_builds():
    assert pdf.build_pdf(_out()).startswith(b"%PDF")


def test_pdf_handles_unsupported_chart():
    out = _out()
    out["results"][0]["chart"] = types.SimpleNamespace(data=[types.SimpleNamespace(type="heatmap")])
    assert pdf.build_pdf(out).startswith(b"%PDF")


def test_prepare_image_and_bad_file():
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (3000, 2000), "white").save(buf, format="PNG")
    jpg = intake.prepare_image(buf.getvalue())
    assert Image.open(io.BytesIO(jpg)).size[0] <= 1600
    try:
        intake.prepare_image(b"not an image")
        assert False
    except ValueError:
        pass


def test_extract_reads_rows(monkeypatch):
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (200, 100), "white").save(buf, format="PNG")
    monkeypatch.setattr(llm, "read_image", lambda *a, **k: '{"rows": [{"date": "5/1/26", "amount": "1,200", "category": "Rent", "extra": 1}, {"amount": null}]}')
    df = intake.extract({"provider": "gemini", "key": "x", "model": "m"}, buf.getvalue(), "expenses")
    assert list(df.columns) == intake.columns("expenses") and len(df) == 2 and df.loc[0, "category"] == "Rent" and df.loc[1, "date"] == ""


def test_extract_rejects_empty(monkeypatch):
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (50, 50)).save(buf, format="PNG")
    monkeypatch.setattr(llm, "read_image", lambda *a, **k: '{"rows": []}')
    try:
        intake.extract({"provider": "gemini", "key": "x", "model": "m"}, buf.getvalue(), "sales")
        assert False
    except ValueError:
        pass


def test_grid_to_csv_drops_blank_rows_and_loads():
    from analyst import datasets
    g = intake.blank_grid("expenses")
    g.loc[0] = ["2026-01-05", "1500", "Rent", "Landlord"]
    csv = intake.grid_to_csv(g)
    df = datasets.load("x.csv", csv)
    std = datasets.standardize("expenses", df, datasets.guess("expenses", df))
    assert len(df) == 1 and std["amount"].iloc[0] == 1500
    assert intake.grid_to_csv(intake.blank_grid("expenses")) is None
