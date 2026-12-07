"""Data health check: size, duplicates, missing values, unreadable values and other obvious problems."""
import pandas as pd

NUMERIC = ("revenue", "cost", "quantity", "unit_price", "profit", "amount", "paid_amount", "on_hand", "unit_cost",
           "reorder_level", "hours", "output", "booked", "capacity", "budget")
DATES = ("date", "due_date")
LABELS = ("product", "category", "channel", "region", "customer", "vendor", "employee")


def _nonblank(s):
    return s.notna() & s.astype(str).str.strip().ne("")


def profile(df, std=None, mapping=None):
    n = len(df)
    dup = int(df.duplicated().sum())
    miss = (df.isna().mean() * 100).round(1)
    missing_table = pd.DataFrame({"Column": miss.index, "Missing %": miss.values, "Type": [str(t) for t in df.dtypes]})
    issues = []
    if n < 30:
        issues.append(f"Only {n} row(s). Results from so little data can be unreliable.")
    if dup:
        issues.append(f"{dup:,} exact duplicate rows ({dup / n:.1%}). Duplicated rows inflate revenue and counts.")
    for c, p in miss.items():
        if p >= 20:
            issues.append(f"Column '{c}' is {p:.0f}% empty.")
        elif p >= 1:
            issues.append(f"Column '{c}' has {p:.1f}% missing values.")
    if std is not None:
        today = pd.Timestamp.today().normalize()
        unreadable_seen = False
        if mapping:                                   # values that were present but could not be read
            for role, col in mapping.items():
                if not col or col not in df.columns or role not in std.columns:
                    continue
                if role in NUMERIC or role in DATES:
                    fut = std.attrs.get("future")
                    skip = fut[2] if (role == "date" and fut) else pd.Series(False, index=std.index)
                    mask = std[role].isna() & _nonblank(df[col]) & ~skip
                    bad = int(mask.sum())
                    if role == "date":
                        unreadable_seen = True
                    if bad:
                        ex = df.loc[mask, col].astype(str).iloc[0]
                        kind = "date" if role in DATES else "number"
                        issues.append(f"Column '{col}': {bad:,} value(s) could not be read as a {kind} (for example '{ex}').")
        if "date" in std.columns:
            if not unreadable_seen:
                bad = int(std["date"].isna().sum())
                if bad:
                    issues.append(f"{bad:,} rows have a date that could not be read.")
            d = std["date"].dropna()
            fut = std.attrs.get("future")
            if fut:
                issues.append(f"{fut[0]:,} rows are dated in the future (for example '{fut[1]}'). They were ignored. Check for typing mistakes.")
            old = int((d < pd.Timestamp("1990-01-01")).sum())
            if old:
                issues.append(f"{old:,} rows are dated before 1990, which is probably a mistake.")
        for role in ("revenue", "amount"):
            if role in std.columns:
                v = std[role].dropna()
                if (v < 0).sum():
                    issues.append(f"{int((v < 0).sum()):,} rows have negative {role} (returns or errors).")
                if len(v) >= 30 and (v == 0).sum() / len(v) >= 0.02:
                    issues.append(f"{int((v == 0).sum()):,} rows have zero {role} ({(v == 0).mean():.0%}). Check they are real.")
                if len(v) >= 30:
                    q1, q3 = v.quantile(0.25), v.quantile(0.75)
                    big = v[v > q3 + 15 * max(q3 - q1, 1e-9)]
                    if 0 < len(big) <= max(5, len(v) * 0.01) and big.max() > 20 * max(v.median(), 1e-9):
                        issues.append(f"{len(big):,} row(s) have unusually large {role} (largest {big.max():,.0f} vs typical {v.median():,.0f}). Possible typing error.")
                    if v.nunique() == 1:
                        issues.append(f"{role.capitalize()} has the same value in every row, so trends and comparisons will be flat.")
        for role in LABELS:
            if role in std.columns:
                s = std[role].dropna().astype(str)
                if s.nunique() > s.str.lower().nunique():
                    issues.append(f"{role.capitalize()} names are written in different ways (for example upper and lower case), so the same item is counted separately.")
    score = max(0, 100 - min(40, dup / max(n, 1) * 400) - min(40, float(miss.mean()) * 2) - 5 * len(issues))
    span = None
    if std is not None and "date" in std and std["date"].notna().any():
        span = (std["date"].min(), std["date"].max())
    return {"rows": n, "cols": df.shape[1], "duplicates": dup, "missing_table": missing_table,
            "issues": issues, "score": round(score), "span": span}
