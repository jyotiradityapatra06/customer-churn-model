"""
Execute Phase 3 SQL business analysis queries and create Power BI views in PostgreSQL 18.
Saves query outputs as CSVs under reports/sql_outputs/.
"""
from pathlib import Path
import re
import pandas as pd
from sqlalchemy import text
from src.database.db_connection import get_engine

ANALYSIS_SQL_PATH = Path("sql/02_business_analysis.sql")
VIEWS_SQL_PATH = Path("sql/03_powerbi_views.sql")
OUTPUT_DIR = Path("reports/sql_outputs")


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
    print(f"[VIEWS] Created/updated Power BI views from {VIEWS_SQL_PATH}")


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
        print(f"[SAVED] {out_path} ({len(df):,} rows)")

    return results


def main() -> None:
    engine = get_engine()
    apply_powerbi_views(engine)
    results = run_business_queries(engine)

    print("\n=== Executive KPI Summary ===")
    print(results["executive_kpi_summary"].to_string(index=False))

    print("\n=== Monthly Churn Rate & Win-Back Trend ===")
    print(results["monthly_churn_trend"].to_string(index=False))


if __name__ == "__main__":
    main()
