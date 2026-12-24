"""
Automated leakage and integrity tests for ChurnIQ Phase 3 ML feature matrix.
"""
from pathlib import Path
import pandas as pd

FEATURES_PATH = Path("data/processed/ml_features_snapshot_2026_03_31.csv")
FORBIDDEN_COLUMNS = {
    "churn_reason",
    "churn_date",
    "cancellation_status",
    "cancellation_date",
}


def test_feature_matrix_shape_and_keys() -> None:
    df = pd.read_csv(FEATURES_PATH)
    assert len(df) == 9489
    assert df["customer_id"].is_unique
    assert set(df["churn_next_90d"]) == {0, 1}


def test_no_missing_values_in_features() -> None:
    df = pd.read_csv(FEATURES_PATH)
    null_counts = df.isna().sum()
    assert int(null_counts.sum()) == 0, f"Unexpected NaNs: {null_counts[null_counts > 0].to_dict()}"


def test_no_forbidden_leakage_columns() -> None:
    df = pd.read_csv(FEATURES_PATH)
    leaked = FORBIDDEN_COLUMNS.intersection(df.columns)
    assert not leaked, f"Forbidden leakage columns present: {sorted(leaked)}"


def test_temporal_boundary_integrity() -> None:
    df = pd.read_csv(FEATURES_PATH)
    assert (df["days_since_last_active"] >= 0).all()
    assert (df["tenure_days"] >= 0).all()
    assert (df["active_days_30d"] <= df["active_days_90d"]).all()
    assert (df["listening_mins_30d"] <= df["listening_mins_90d"]).all()
