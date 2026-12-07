"""Ways real-world sales files get damaged. Each takes the clean sales table and the business's own column names."""
import numpy as np
import pandas as pd

RNG = np.random.default_rng(5)


def _pick(df, frac):
    return df.sample(frac=frac, random_state=1).index


def none(df, c):
    return df


def missing_10pct(df, c):
    for k in (c["customer"], c["product"], c["channel"], c["region"], c["quantity"]):
        df.loc[_pick(df, 0.10), k] = np.nan
    return df


def revenue_half_empty(df, c):
    df.loc[_pick(df, 0.5), c["revenue"]] = np.nan
    return df


def duplicates_10pct(df, c):
    return pd.concat([df, df.sample(frac=0.10, random_state=2)], ignore_index=True)


def currency_text(df, c):
    df[c["revenue"]] = ["Rs " + format(v, ",.2f") if i % 2 else "$" + format(v, ",.0f") for i, v in enumerate(df[c["revenue"]])]
    return df


def mixed_dates(df, c):
    d = pd.to_datetime(df[c["date"]])
    fmts = ["%Y-%m-%d", "%d %b %Y", "%Y/%m/%d", "%b %d, %Y"]
    df[c["date"]] = [x.strftime(fmts[i % 4]) for i, x in enumerate(d)]
    return df


def negative_returns(df, c):
    df.loc[_pick(df, 0.05), c["revenue"]] *= -1
    return df


def zero_revenue(df, c):
    df.loc[_pick(df, 0.10), c["revenue"]] = 0
    return df


def future_dates(df, c):
    d = pd.to_datetime(df[c["date"]])
    d.loc[_pick(df, 0.02)] = pd.Timestamp("2035-05-01")
    df[c["date"]] = d.dt.strftime("%Y-%m-%d")
    return df


def outliers(df, c):
    df.loc[_pick(df, 0.002), c["revenue"]] *= 5000
    return df


def case_variants(df, c):
    idx = _pick(df, 0.3)
    df.loc[idx, c["product"]] = df.loc[idx, c["product"]].str.lower()
    return df


def single_row(df, c):
    return df.head(1)


def two_rows_same_day(df, c):
    d = df.head(2).copy()
    d[c["date"]] = df[c["date"]].iloc[0]
    return d


def one_customer(df, c):
    df[c["customer"]] = "CU0001"
    return df


def blank_optional_cols(df, c):
    for k in (c["customer"], c["product"], c["category"], c["channel"], c["region"], c["cost"]):
        df[k] = np.nan
    return df


def constant_revenue(df, c):
    df[c["revenue"]] = 100
    return df


def garbage_dates(df, c):
    df[c["date"]] = df[c["date"]].astype(object)
    df.loc[_pick(df, 0.05), c["date"]] = "tbd"
    return df


def shuffled_with_junk(df, c):
    cols = list(df.columns)
    RNG.shuffle(cols)
    df = df[cols].copy()
    df["Notes"] = "ok"
    df["Unnamed: 99"] = np.nan
    df[" "] = ""
    return df


def error_unknown_text(df, c):
    df[c["revenue"]] = df[c["revenue"]].astype(object)
    idx = _pick(df, 0.05)
    df.loc[idx, c["revenue"]] = np.where(RNG.random(len(idx)) > 0.5, "ERROR", "UNKNOWN")
    return df


def header_only(df, c):
    return df.head(0)


def unicode_names(df, c):
    df[c["product"]] = df[c["product"]] + " \u2615 \u0b95\u0bbe\u0baa\u0bbf"
    return df


def padded_numbers(df, c):
    df[c["revenue"]] = ["  " + str(v) + "  " for v in df[c["revenue"]]]
    return df


MUTATIONS = {f.__name__: f for f in [none, missing_10pct, revenue_half_empty, duplicates_10pct, currency_text, mixed_dates,
                                     negative_returns, zero_revenue, future_dates, outliers, case_variants, single_row,
                                     two_rows_same_day, one_customer, blank_optional_cols, constant_revenue, garbage_dates,
                                     shuffled_with_junk, error_unknown_text, header_only, unicode_names, padded_numbers]}
EXPECT_LOAD_ERROR = {"header_only"}
PARSE_OK = {"currency_text", "mixed_dates", "padded_numbers", "shuffled_with_junk", "unicode_names"}
DETECT = {"missing_10pct": "missing values", "revenue_half_empty": "empty", "duplicates_10pct": "duplicate", "negative_returns": "negative",
          "zero_revenue": "zero", "future_dates": "future", "outliers": "unusually large", "case_variants": "different ways",
          "single_row": "only", "two_rows_same_day": "only", "blank_optional_cols": "empty", "constant_revenue": "same value",
          "garbage_dates": "could not be read", "error_unknown_text": "could not be read"}
