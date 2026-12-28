"""
Read raw ChurnIQ CSVs from data/raw/ (without modifying them), enforce schema types
and standardized null handling, and export cleaned tables to data/interim/.
"""
from pathlib import Path
import time
import pandas as pd

from src.utils.config import INTERIM_DATA_DIR, RAW_DATA_DIR
from src.utils.logging_config import get_logger

RAW_DIR: Path = RAW_DATA_DIR
INTERIM_DIR: Path = INTERIM_DATA_DIR
logger = get_logger(__name__)


def clean_customers(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["registration_date"] = pd.to_datetime(out["registration_date"]).dt.date
    out["age"] = out["age"].astype("Int64")
    out["gender"] = out["gender"].fillna("Unknown").str.strip()
    out["city"] = out["city"].fillna("Unknown").str.strip()
    out["subscription_source"] = out["subscription_source"].str.strip()
    out["customer_segment"] = out["customer_segment"].str.strip()
    return out


def clean_subscriptions(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    date_cols = [
        "transaction_date",
        "subscription_start_date",
        "subscription_expiry_date",
        "cancellation_date",
    ]
    for col in date_cols:
        out[col] = pd.to_datetime(out[col], errors="coerce").dt.date
    out["plan_price"] = out["plan_price"].astype(float).round(2)
    out["actual_amount_paid"] = out["actual_amount_paid"].astype(float).round(2)
    out["auto_renew"] = out["auto_renew"].astype(bool)
    return out


def clean_customer_activity(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["activity_date"] = pd.to_datetime(out["activity_date"]).dt.date
    out["last_active_date"] = pd.to_datetime(out["last_active_date"], errors="coerce").dt.date
    int_cols = ["listening_minutes", "songs_played", "unique_songs_played", "sessions_count"]
    for col in int_cols:
        out[col] = out[col].astype("int64")
    # Sort chronologically to support simulated historical event ingestion
    out = out.sort_values(["activity_date", "customer_id", "activity_id"]).reset_index(drop=True)
    return out


def clean_support_interactions(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["interaction_date"] = pd.to_datetime(out["interaction_date"]).dt.date
    out["resolution_time_hours"] = out["resolution_time_hours"].round(2)
    out["customer_satisfaction_score"] = out["customer_satisfaction_score"].round(1)
    return out


def clean_churn_events(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for col in ["expiry_date", "churn_date", "reactivation_date"]:
        out[col] = pd.to_datetime(out[col], errors="coerce").dt.date
    return out


def clean_churn_labels(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for col in ["observation_date", "churn_date"]:
        out[col] = pd.to_datetime(out[col], errors="coerce").dt.date
    out["churn"] = out["churn"].astype("int64")
    return out


def clean_ml_snapshot_labels(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["snapshot_date"] = pd.to_datetime(out["snapshot_date"]).dt.date
    out["horizon_end_date"] = pd.to_datetime(out["horizon_end_date"]).dt.date
    out["churn_next_90d"] = out["churn_next_90d"].astype("int64")
    return out


def run_cleaning() -> dict[str, int]:
    start_time = time.perf_counter()
    INTERIM_DIR.mkdir(parents=True, exist_ok=True)
    logger.info("Starting data cleaning pipeline: %s -> %s", RAW_DIR, INTERIM_DIR)
    pipeline = {
        "customers": clean_customers,
        "subscriptions": clean_subscriptions,
        "customer_activity": clean_customer_activity,
        "support_interactions": clean_support_interactions,
        "churn_events": clean_churn_events,
        "churn_labels": clean_churn_labels,
        "ml_snapshot_labels": clean_ml_snapshot_labels,
    }

    row_counts = {}
    for name, cleaner in pipeline.items():
        raw_path = RAW_DIR / f"{name}.csv"
        df_raw = pd.read_csv(raw_path)
        df_clean = cleaner(df_raw)
        out_path = INTERIM_DIR / f"{name}.csv"
        df_clean.to_csv(out_path, index=False)
        row_counts[name] = len(df_clean)
        logger.info("Cleaned %s: %s rows -> %s", name, f"{len(df_clean):,}", out_path)

    elapsed = time.perf_counter() - start_time
    logger.info("Data cleaning complete (%d tables in %.2fs)", len(row_counts), elapsed)
    return row_counts


if __name__ == "__main__":
    run_cleaning()