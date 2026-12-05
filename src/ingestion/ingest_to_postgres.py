"""
Apply PostgreSQL DDL and simulate historical ingestion of cleaned ChurnIQ tables.
Core entities load first, followed by chronological batched ingestion of customer_activity.
"""
from pathlib import Path
import time
import pandas as pd
from sqlalchemy import text
from src.database.db_connection import get_engine, verify_connection

INTERIM_DIR = Path("data/interim")
SCHEMA_PATH = Path("sql/01_schema.sql")

CORE_TABLES = [
    "customers",
    "subscriptions",
    "support_interactions",
    "churn_events",
    "churn_labels",
    "ml_snapshot_labels",
]


def apply_schema(engine) -> None:
    ddl_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with engine.begin() as conn:
        conn.execute(text(ddl_sql))
    print(f"[SCHEMA] Applied {SCHEMA_PATH}")


def ingest_core_tables(engine) -> dict[str, int]:
    loaded_counts = {}
    for table in CORE_TABLES:
        csv_path = INTERIM_DIR / f"{table}.csv"
        df = pd.read_csv(csv_path)
        df.to_sql(
            name=table,
            con=engine,
            if_exists="append",
            index=False,
            method="multi",
            chunksize=5000,
        )
        loaded_counts[table] = len(df)
        print(f"[INGESTED] {table}: {len(df):,} rows")
    return loaded_counts


def simulate_activity_stream(engine, batch_size: int = 50000) -> int:
    """
    Simulate chronological batch ingestion of daily listening summaries.
    """
    activity_path = INTERIM_DIR / "customer_activity.csv"
    total_loaded = 0
    start_time = time.perf_counter()

    for batch_idx, chunk in enumerate(pd.read_csv(activity_path, chunksize=batch_size), start=1):
        chunk.to_sql(
            name="customer_activity",
            con=engine,
            if_exists="append",
            index=False,
            method="multi",
            chunksize=10000,
        )
        total_loaded += len(chunk)
        min_dt = chunk["activity_date"].min()
        max_dt = chunk["activity_date"].max()
        elapsed = time.perf_counter() - start_time
        print(
            f"[STREAM BATCH {batch_idx:02d}] +{len(chunk):,} rows "
            f"({min_dt} -> {max_dt}) | cumulative={total_loaded:,} | elapsed={elapsed:.2f}s"
        )

    elapsed = time.perf_counter() - start_time
    print(f"[INGESTED] customer_activity complete: {total_loaded:,} rows in {elapsed:.2f}s")
    return total_loaded


def verify_db_counts(engine, expected: dict[str, int]) -> None:
    print("\n--- PostgreSQL Row Count Reconciliation ---")
    with engine.connect() as conn:
        for table, exp_count in expected.items():
            db_count = conn.execute(text(f"SELECT COUNT(*) FROM {table};")).scalar_one()
            status = "PASS" if db_count == exp_count else "MISMATCH"
            print(f"{status:8s} | {table:22s} | interim={exp_count:,} | postgres={db_count:,}")
            if db_count != exp_count:
                raise RuntimeError(f"Row count mismatch on {table}: {db_count} != {exp_count}")


def main() -> None:
    engine = get_engine()
    pg_version = verify_connection(engine)
    print(f"[CONNECTED] {pg_version.split(',')[0]}")

    apply_schema(engine)
    expected_counts = ingest_core_tables(engine)
    expected_counts["customer_activity"] = simulate_activity_stream(engine, batch_size=50000)
    verify_db_counts(engine, expected_counts)


if __name__ == "__main__":
    main()
