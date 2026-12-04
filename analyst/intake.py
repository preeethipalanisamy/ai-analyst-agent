"""Getting paper records into the app: read a photo with AI, or type rows into a grid.

Everything produced here is shown to the user in an editable table and must be confirmed
before it is used, because reading handwriting can make mistakes.
"""
import io
import pandas as pd
from . import datasets, llm

SYSTEM = ("You read photos of handwritten or printed business records and copy them into a table. "
          "Copy values exactly as written. Never calculate, correct or invent anything.")


def columns(ds):
    return list(datasets.DATASETS[ds]["template"][0].keys())


def prepare_image(data, max_side=1600):
    """Fix rotation, shrink and convert to JPEG so uploads are small and fast."""
    from PIL import Image, ImageOps
    try:
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
    except Exception as e:
        raise ValueError("this does not look like an image file") from e
    img = img.convert("RGB")
    img.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


def blank_grid(ds, rows=5):
    return pd.DataFrame({c: [""] * rows for c in columns(ds)})


def rows_to_df(rows, ds):
    cols = columns(ds)
    df = pd.DataFrame(rows if isinstance(rows, list) else [])
    for c in cols:
        if c not in df.columns:
            df[c] = None
    df = df[cols].astype(object).where(df[cols].notna(), "")
    return df.reset_index(drop=True)


def extract(cfg, image_bytes, ds):
    """Read a photo of records for dataset `ds`. Returns an editable DataFrame."""
    jpeg = prepare_image(image_bytes)
    cols = columns(ds)
    prompt = (f"This photo shows records for: {datasets.label(ds)}.\n"
              f"Return ONLY JSON like {{\"rows\": [{{" + ", ".join(f'"{c}": ...' for c in cols) + "}}]}}.\n"
              "Rules: one object per record. Use exactly these keys. Copy text and numbers exactly as written. "
              "Use null for anything you cannot read or that is missing. Keep dates as written. "
              "Skip headings, totals and notes. Do not add rows that are not in the photo.")
    data = llm.parse_json(llm.read_image(cfg, SYSTEM, prompt, jpeg))
    rows = data.get("rows")
    if not isinstance(rows, list) or not rows:
        raise ValueError("no records could be read from this photo")
    return rows_to_df([r for r in rows if isinstance(r, dict)], ds)


def grid_to_csv(df):
    """CSV bytes of the non-empty rows, or None if the grid is empty."""
    d = df.copy().astype(object)
    d = d.where(d.notna(), "")
    d = d[~(d.astype(str).apply(lambda col: col.str.strip()).eq("").all(axis=1))]
    if d.empty:
        return None
    return d.to_csv(index=False).encode("utf-8")
