"""
Execute Phase 3 SQL business analysis queries and create Power BI views in PostgreSQL 18.
Saves query outputs as CSVs under reports/sql_outputs/.
"""
from pathlib import Path
import re
import time
import pandas as pd
from sqlalchemy import text
from src.database.db_connection import get_engine
from src.utils.config import (
    BUSINESS_ANALYSIS_SQL_PATH,
    POWERBI_VIEWS_SQL_PATH,
    SQL_OUTPUTS_DIR,
)
from src.utils.logging_config import get_logger

ANALYSIS_SQL_PATH: Path = BUSINESS_ANALYSIS_SQL_PATH
VIEWS_SQL_PATH: Path = POWERBI_VIEWS_SQL_PATH
OUTPUT_DIR: Path = SQL_OUTPUTS_DIR
logger = get_logger(__name__)


def parse_named_queries(sql_text: str) -> list[tuple[str, str]]:
    """
    Split a SQL file into (query_name, sql_statement) pairs using '-- [QUERY: name]' markers.
    """
    pattern = re.compile(r"--\s*\[QUERY:\s*([a-zA-Z0-9_]+)\s*\]")
    matches = list(pattern.finditer(sql_text))
    queries = []
    for i, match in enumerate(matches):
        name = match.group(1)
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(sql_text)
        stmt = sql_text[start:end].strip().rstrip(";") + ";"
        queries.append((name, stmt))
    return queries


def apply_powerbi_views(engine) -> None:
    views_sql = VIEWS_SQL_PATH.read_text(encoding="utf-8")
    with engine.begin() as conn:
        conn.execute(text(views_sql))
    logger.info("Created/updated Power BI views from %s", VIEWS_SQL_PATH)


def run_business_queries(engine) -> dict[str, pd.DataFrame]:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    sql_text = ANALYSIS_SQL_PATH.read_text(encoding="utf-8")
    queries = parse_named_queries(sql_text)
    results = {}

    for name, stmt in queries:
        df = pd.read_sql_query(text(stmt), engine)
        out_path = OUTPUT_DIR / f"{name}.csv"
        df.to_csv(out_path, index=False)
        results[name] = df
        logger.info("Saved %s (%s rows)", out_path, f"{len(df):,}")

    return results


def main() -> None:
    start_time = time.perf_counter()
    logger.info("Starting SQL business analysis stage")
    engine = get_engine()
    apply_powerbi_views(engine)
    results = run_business_queries(engine)

    print("\n=== Executive KPI Summary ===")
    print(results["executive_kpi_summary"].to_string(index=False))

    print("\n=== Monthly Churn Rate & Win-Back Trend ===")
    print(results["monthly_churn_trend"].to_string(index=False))
    logger.info("SQL business analysis complete in %.2fs", time.perf_counter() - start_time)


if __name__ == "__main__":
    main()
