"""
Apply PostgreSQL DDL and simulate historical ingestion of cleaned ChurnIQ tables.
Core entities load first, followed by chronological batched ingestion of customer_activity.
"""
from pathlib import Path
import time
import pandas as pd
from sqlalchemy import text
from src.database.db_connection import get_engine, verify_connection
from src.utils.config import (
    ACTIVITY_INGEST_CHUNKSIZE,
    ACTIVITY_STREAM_BATCH_SIZE,
    CORE_INGEST_CHUNKSIZE,
    CORE_TABLES as CONFIG_CORE_TABLES,
    INTERIM_DATA_DIR,
    SCHEMA_SQL_PATH,
)
from src.utils.logging_config import get_logger

INTERIM_DIR: Path = INTERIM_DATA_DIR
SCHEMA_PATH: Path = SCHEMA_SQL_PATH
CORE_TABLES = list(CONFIG_CORE_TABLES)
logger = get_logger(__name__)


def apply_schema(engine) -> None:
    ddl_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with engine.begin() as conn:
        conn.execute(text(ddl_sql))
    logger.info("Applied schema DDL from %s", SCHEMA_PATH)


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
            chunksize=CORE_INGEST_CHUNKSIZE,
        )
        loaded_counts[table] = len(df)
        logger.info("Ingested %s: %s rows from %s", table, f"{len(df):,}", csv_path)
    return loaded_counts


def simulate_activity_stream(engine, batch_size: int = ACTIVITY_STREAM_BATCH_SIZE) -> int:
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
            chunksize=ACTIVITY_INGEST_CHUNKSIZE,
        )
        total_loaded += len(chunk)
        min_dt = chunk["activity_date"].min()
        max_dt = chunk["activity_date"].max()
        elapsed = time.perf_counter() - start_time
        logger.info(
            "Stream batch %02d: +%s rows (%s -> %s) | cumulative=%s | elapsed=%.2fs",
            batch_idx,
            f"{len(chunk):,}",
            min_dt,
            max_dt,
            f"{total_loaded:,}",
            elapsed,
        )

    elapsed = time.perf_counter() - start_time
    logger.info("customer_activity ingestion complete: %s rows in %.2fs", f"{total_loaded:,}", elapsed)
    return total_loaded


def verify_db_counts(engine, expected: dict[str, int]) -> None:
    logger.info("Starting PostgreSQL row count reconciliation")
    with engine.connect() as conn:
        for table, exp_count in expected.items():
            db_count = conn.execute(text(f"SELECT COUNT(*) FROM {table};")).scalar_one()
            status = "PASS" if db_count == exp_count else "MISMATCH"
            logger.info("%s | %s | interim=%s | postgres=%s", status, table, f"{exp_count:,}", f"{db_count:,}")
            if db_count != exp_count:
                raise RuntimeError(f"Row count mismatch on {table}: {db_count} != {exp_count}")


def main() -> None:
    start_time = time.perf_counter()
    engine = get_engine()
    pg_version = verify_connection(engine)
    logger.info("Connected to %s", pg_version.split(",")[0])

    apply_schema(engine)
    expected_counts = ingest_core_tables(engine)
    expected_counts["customer_activity"] = simulate_activity_stream(
        engine, batch_size=ACTIVITY_STREAM_BATCH_SIZE
    )
    verify_db_counts(engine, expected_counts)
    logger.info("PostgreSQL ingestion pipeline complete in %.2fs", time.perf_counter() - start_time)


if __name__ == "__main__":
    main()
