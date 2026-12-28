"""
Leakage-free ML feature engineering pipeline for ChurnIQ.
Reads from PostgreSQL 18, enforces a strict <= 2026-03-31 temporal cutoff on all
behavioral, billing, and support tables, and outputs data/processed/ml_features_snapshot_2026_03_31.csv.
"""
from pathlib import Path
import time
import numpy as np
import pandas as pd
from sqlalchemy import text
from src.database.db_connection import get_engine
from src.utils.config import (
    FEATURES_SNAPSHOT_PATH,
    FORBIDDEN_LEAKAGE_COLUMNS,
    SNAPSHOT_DATE as CONFIG_SNAPSHOT_DATE,
)
from src.utils.logging_config import get_logger

SNAPSHOT_DATE = pd.Timestamp(CONFIG_SNAPSHOT_DATE)
OUTPUT_PATH: Path = FEATURES_SNAPSHOT_PATH
FORBIDDEN_COLUMNS = set(FORBIDDEN_LEAKAGE_COLUMNS)
logger = get_logger(__name__)


def _monthly_equiv_price(plan: str, price: float) -> float:
    if "Annual" in plan:
        return round(price / 12.0, 2)
    if "Quarterly" in plan:
        return round(price / 3.0, 2)
    return round(price, 2)


def build_feature_matrix() -> pd.DataFrame:
    engine = get_engine()

    # 1. Base population: 9,489 customers active on 2026-03-31
    labels_df = pd.read_sql_query(
        text("SELECT customer_id, churn_next_90d FROM ml_snapshot_labels ORDER BY customer_id;"),
        engine,
    )
    customers_df = pd.read_sql_query(
        text(
            """
            SELECT customer_id, registration_date, age, gender, city,
                   subscription_source, customer_segment
            FROM customers;
            """
        ),
        engine,
        parse_dates=["registration_date"],
    )

    # 2. Strict cutoff <= 2026-03-31 on subscriptions (excluding forbidden cancellation_* columns)
    subs_df = pd.read_sql_query(
        text(
            """
            SELECT customer_id, subscription_plan, transaction_date, plan_price,
                   actual_amount_paid, subscription_start_date, subscription_expiry_date,
                   auto_renew
            FROM subscriptions
            WHERE transaction_date <= DATE '2026-03-31';
            """
        ),
        engine,
        parse_dates=["transaction_date", "subscription_start_date", "subscription_expiry_date"],
    )

    # 3. Strict cutoff <= 2026-03-31 on customer_activity
    activity_df = pd.read_sql_query(
        text(
            """
            SELECT customer_id, activity_date, listening_minutes, songs_played,
                   unique_songs_played, sessions_count
            FROM customer_activity
            WHERE activity_date <= DATE '2026-03-31';
            """
        ),
        engine,
        parse_dates=["activity_date"],
    )

    # 4. Strict cutoff <= 2026-03-31 on support_interactions
    support_df = pd.read_sql_query(
        text(
            """
            SELECT customer_id, interaction_date, resolution_status,
                   resolution_time_hours, customer_satisfaction_score
            FROM support_interactions
            WHERE interaction_date <= DATE '2026-03-31';
            """
        ),
        engine,
        parse_dates=["interaction_date"],
    )

    # --- Demographics & Tenure ---
    df = labels_df.merge(customers_df, on="customer_id", how="left")
    df["tenure_days"] = (SNAPSHOT_DATE - df["registration_date"]).dt.days.astype(int)
    df["age_is_missing"] = df["age"].isna().astype(int)
    df["age"] = df["age"].fillna(df["age"].median()).astype(float)
    df = df.drop(columns=["registration_date"])

    # --- Subscription & Billing State at Snapshot ---
    subs_sorted = subs_df.sort_values(
        ["customer_id", "transaction_date", "subscription_expiry_date"]
    )
    latest_sub = subs_sorted.groupby("customer_id", as_index=False).last()
    latest_sub["monthly_equiv_price"] = [
        _monthly_equiv_price(p, float(pr))
        for p, pr in zip(latest_sub["subscription_plan"], latest_sub["plan_price"])
    ]
    latest_sub["auto_renew"] = latest_sub["auto_renew"].astype(int)
    latest_sub["days_until_expiry"] = (
        latest_sub["subscription_expiry_date"] - SNAPSHOT_DATE
    ).dt.days.astype(int)
    latest_sub["in_grace_at_snapshot"] = (latest_sub["days_until_expiry"] < 0).astype(int)
    latest_sub["discount_ratio"] = (
        latest_sub["actual_amount_paid"].astype(float)
        / latest_sub["plan_price"].astype(float).replace(0, np.nan)
    ).fillna(1.0).round(4)

    sub_agg = subs_df.groupby("customer_id", as_index=False).agg(
        total_paid_to_date=("actual_amount_paid", "sum"),
        txn_count=("transaction_date", "count"),
    )
    sub_agg["total_paid_to_date"] = sub_agg["total_paid_to_date"].astype(float).round(2)
    sub_agg["renewal_count"] = (sub_agg["txn_count"] - 1).clip(lower=0).astype(int)

    df = df.merge(
        latest_sub[
            [
                "customer_id",
                "subscription_plan",
                "plan_price",
                "monthly_equiv_price",
                "auto_renew",
                "days_until_expiry",
                "in_grace_at_snapshot",
                "discount_ratio",
            ]
        ],
        on="customer_id",
        how="left",
    ).merge(
        sub_agg[["customer_id", "total_paid_to_date", "renewal_count"]],
        on="customer_id",
        how="left",
    )
    df["plan_price"] = df["plan_price"].astype(float)

    # --- Engagement & Recency (<= 2026-03-31) ---
    cutoff_30d = SNAPSHOT_DATE - pd.Timedelta(days=30)
    cutoff_90d = SNAPSHOT_DATE - pd.Timedelta(days=90)

    last_act = activity_df.groupby("customer_id", as_index=False)["activity_date"].max()
    last_act["days_since_last_active"] = (
        SNAPSHOT_DATE - last_act["activity_date"]
    ).dt.days.astype(int)

    act_30d = (
        activity_df[activity_df["activity_date"] > cutoff_30d]
        .groupby("customer_id", as_index=False)
        .agg(
            active_days_30d=("activity_date", "count"),
            listening_mins_30d=("listening_minutes", "sum"),
        )
    )
    act_90d = (
        activity_df[activity_df["activity_date"] > cutoff_90d]
        .groupby("customer_id", as_index=False)
        .agg(
            active_days_90d=("activity_date", "count"),
            listening_mins_90d=("listening_minutes", "sum"),
            songs_played_90d=("songs_played", "sum"),
            unique_songs_played_90d=("unique_songs_played", "sum"),
            sessions_count_90d=("sessions_count", "sum"),
        )
    )

    df = (
        df.merge(last_act[["customer_id", "days_since_last_active"]], on="customer_id", how="left")
        .merge(act_30d, on="customer_id", how="left")
        .merge(act_90d, on="customer_id", how="left")
    )

    # Fill customers with no activity in the window cleanly
    df["days_since_last_active"] = (
        df["days_since_last_active"].fillna(df["tenure_days"]).clip(lower=0).astype(int)
    )
    for col in [
        "active_days_30d",
        "listening_mins_30d",
        "active_days_90d",
        "listening_mins_90d",
        "songs_played_90d",
        "unique_songs_played_90d",
        "sessions_count_90d",
    ]:
        df[col] = df[col].fillna(0).astype(int)

    df["activity_trend_ratio"] = (
        df["listening_mins_30d"]
        / ((df["listening_mins_90d"] - df["listening_mins_30d"]) / 2.0 + 1.0)
    ).round(4)
    df["song_diversity_ratio"] = np.where(
        df["songs_played_90d"] > 0,
        df["unique_songs_played_90d"] / df["songs_played_90d"],
        0.0,
    ).round(4)
    df["avg_session_minutes"] = np.where(
        df["sessions_count_90d"] > 0,
        df["listening_mins_90d"] / df["sessions_count_90d"],
        0.0,
    ).round(2)
    df = df.drop(columns=["songs_played_90d", "unique_songs_played_90d", "sessions_count_90d"])

    # --- Support Friction (<= 2026-03-31) ---
    sup_90d = (
        support_df[support_df["interaction_date"] > cutoff_90d]
        .groupby("customer_id", as_index=False)
        .size()
        .rename(columns={"size": "total_tickets_90d"})
    )
    sup_all = support_df.assign(
        is_unresolved=(support_df["resolution_status"] != "Resolved").astype(int)
    ).groupby("customer_id", as_index=False).agg(
        unresolved_tickets_count=("is_unresolved", "sum"),
        avg_csat_score=("customer_satisfaction_score", "mean"),
        max_resolution_hours=("resolution_time_hours", "max"),
    )

    df = df.merge(sup_90d, on="customer_id", how="left").merge(
        sup_all, on="customer_id", how="left"
    )
    df["total_tickets_90d"] = df["total_tickets_90d"].fillna(0).astype(int)
    df["unresolved_tickets_count"] = df["unresolved_tickets_count"].fillna(0).astype(int)
    df["csat_missing"] = df["avg_csat_score"].isna().astype(int)
    csat_median = df["avg_csat_score"].median()
    df["avg_csat_score"] = df["avg_csat_score"].fillna(csat_median).round(2)
    df["max_resolution_hours"] = df["max_resolution_hours"].fillna(0.0).round(2)

    # Guard against accidental leakage columns
    leaked = FORBIDDEN_COLUMNS.intersection(df.columns)
    if leaked:
        raise RuntimeError(f"Forbidden leakage columns detected: {sorted(leaked)}")

    return df


def main() -> None:
    start_time = time.perf_counter()
    logger.info("Starting feature engineering pipeline (snapshot=%s)", SNAPSHOT_DATE.date())
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    df = build_feature_matrix()
    df.to_csv(OUTPUT_PATH, index=False)
    logger.info(
        "Saved %s | shape=%s | churn_rate=%.4f | elapsed=%.2fs",
        OUTPUT_PATH,
        df.shape,
        df["churn_next_90d"].mean(),
        time.perf_counter() - start_time,
    )


if __name__ == "__main__":
    main()
