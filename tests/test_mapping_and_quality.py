"""Column recognition, derived columns, future dates and the data-quality report."""
import pandas as pd
from analyst import datasets, mapping, profiling


def _g(cols):
    return {r: c for r, c in mapping.guess_mapping(pd.DataFrame(columns=cols)).items() if c}


def test_whole_word_matching_does_not_mistake_salesman_for_revenue():
    g = _g(["Invoice Date", "Salesman", "Invoice Value", "Sales Mode"])
    assert g["revenue"] == "Invoice Value" and g["channel"] == "Sales Mode"


def test_best_synonym_wins_over_column_order():
    g = _g(["Segment", "Country", "Region", "Product ID", "Product Name", "Category", "Order Date", "Sales"])
    assert g["category"] == "Category" and g["region"] == "Region" and g["product"] == "Product Name"


def test_everyday_names_for_other_businesses():
    g = _g(["Visit Date", "Receipt No", "Patient ID", "Treatment", "Sessions", "Fee Charged", "Referred By", "Branch"])
    assert g["revenue"] == "Fee Charged" and g["customer"] == "Patient ID" and g["channel"] == "Referred By" and g["region"] == "Branch"


def test_revenue_and_cost_are_derived_when_missing():
    df = pd.DataFrame({"InvoiceDate": ["2026-01-01"], "Quantity": [2], "UnitPrice": [5.0], "Profit": [4.0]})
    std = datasets.standardize("sales", df, datasets.guess("sales", df))
    assert std["revenue"].iloc[0] == 10 and std["cost"].iloc[0] == 6


def test_future_dates_are_ignored_and_reported():
    df = pd.DataFrame({"date": ["2026-01-01", "2035-05-01"] * 20, "revenue": [10, 20] * 20})
    m = datasets.guess("sales", df)
    std = datasets.standardize("sales", df, m)
    assert std["date"].notna().sum() == 20
    assert any("future" in i for i in profiling.profile(df, std, m)["issues"])


def test_unreadable_values_and_duplicates_are_reported():
    df = pd.DataFrame({"date": pd.date_range("2026-01-01", periods=40).strftime("%Y-%m-%d"), "revenue": ["ERROR", "UNKNOWN"] + [100] * 38})
    df = pd.concat([df, df.head(3)])
    m = datasets.guess("sales", df)
    issues = " ".join(profiling.profile(df, datasets.standardize("sales", df, m), m)["issues"])
    assert "could not be read as a number" in issues and "duplicate" in issues


def test_named_empty_column_is_kept_so_it_can_be_reported():
    df = pd.DataFrame({"date": ["2026-01-01"], "revenue": [5], "Customer": [None], "Unnamed: 3": [None]})
    out = datasets.load("x.csv", df.to_csv(index=False).encode())
    assert "Customer" in out.columns and "Unnamed: 3" not in out.columns
