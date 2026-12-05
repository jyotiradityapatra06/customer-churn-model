"""
Automated data quality and schema contract tests for ChurnIQ Phase 2.
"""
from pathlib import Path
import pandas as pd
import pytest

RAW_DIR = Path("data/raw")
INTERIM_DIR = Path("data/interim")

EXPECTED_COUNTS = {
    "customers": 15000,
    "subscriptions": 78768,
    "customer_activity": 443315,
    "support_interactions": 9971,
    "churn_events": 4360,
    "churn_labels": 15000,
    "ml_snapshot_labels": 9489,
}


@pytest.mark.parametrize("table,expected_rows", EXPECTED_COUNTS.items())
def test_raw_and_interim_row_counts_match(table: str, expected_rows: int) -> None:
    raw_df = pd.read_csv(RAW_DIR / f"{table}.csv")
    interim_df = pd.read_csv(INTERIM_DIR / f"{table}.csv")
    assert len(raw_df) == expected_rows
    assert len(interim_df) == expected_rows


def test_customers_demographics_standardized() -> None:
    df = pd.read_csv(INTERIM_DIR / "customers.csv")
    assert df["customer_id"].is_unique
    assert df["gender"].isna().sum() == 0
    assert df["city"].isna().sum() == 0
    assert "Unknown" in set(df["gender"])
    assert "Unknown" in set(df["city"])


def test_activity_chronologically_sorted() -> None:
    df = pd.read_csv(INTERIM_DIR / "customer_activity.csv", usecols=["activity_id", "activity_date"])
    assert df["activity_id"].is_unique
    assert df["activity_date"].is_monotonic_increasing


def test_ml_snapshot_window_and_labels() -> None:
    df = pd.read_csv(INTERIM_DIR / "ml_snapshot_labels.csv")
    assert df["customer_id"].is_unique
    assert set(df["snapshot_date"]) == {"2026-03-31"}
    assert set(df["horizon_end_date"]) == {"2026-06-29"}
    assert set(df["churn_next_90d"]) == {0, 1}