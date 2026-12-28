"""
Centralized configuration and path management for ChurnIQ (Phase 1).

All paths are resolved relative to PROJECT_ROOT using pathlib.Path so modules
behave identically regardless of the caller's current working directory on
Windows or Linux. Business and simulation defaults preserve existing behavior.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

# ---------------------------------------------------------------------------
# Directory layout (resolved relative to repository root)
# ---------------------------------------------------------------------------
PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]

DATA_DIR: Path = PROJECT_ROOT / "data"
RAW_DATA_DIR: Path = DATA_DIR / "raw"
INTERIM_DATA_DIR: Path = DATA_DIR / "interim"
PROCESSED_DATA_DIR: Path = DATA_DIR / "processed"

SQL_DIR: Path = PROJECT_ROOT / "sql"
MODELS_DIR: Path = PROJECT_ROOT / "models"
REPORTS_DIR: Path = PROJECT_ROOT / "reports"
FIGURES_DIR: Path = REPORTS_DIR / "figures"
SQL_OUTPUTS_DIR: Path = REPORTS_DIR / "sql_outputs"
DOCS_DIR: Path = PROJECT_ROOT / "docs"
VALIDATION_DIR: Path = DOCS_DIR / "validation"
NOTEBOOKS_DIR: Path = PROJECT_ROOT / "notebooks"
POWERBI_DIR: Path = PROJECT_ROOT / "powerbi"

# ---------------------------------------------------------------------------
# Key artifact and script paths
# ---------------------------------------------------------------------------
ENV_FILE_PATH: Path = PROJECT_ROOT / ".env"

SCHEMA_SQL_PATH: Path = SQL_DIR / "01_schema.sql"
BUSINESS_ANALYSIS_SQL_PATH: Path = SQL_DIR / "02_business_analysis.sql"
POWERBI_VIEWS_SQL_PATH: Path = SQL_DIR / "03_powerbi_views.sql"
POWERBI_ML_VIEW_SQL_PATH: Path = SQL_DIR / "04_powerbi_ml_view.sql"

FEATURES_SNAPSHOT_PATH: Path = PROCESSED_DATA_DIR / "ml_features_snapshot_2026_03_31.csv"
BEST_MODEL_PATH: Path = MODELS_DIR / "churniq_best_model.joblib"
MODEL_METRICS_PATH: Path = REPORTS_DIR / "model_metrics.csv"
PREDICTIONS_SNAPSHOT_PATH: Path = SQL_OUTPUTS_DIR / "ml_churn_predictions_snapshot.csv"
MONTHLY_TREND_PATH: Path = SQL_OUTPUTS_DIR / "monthly_churn_trend.csv"
VALIDATION_SCRIPT_PATH: Path = VALIDATION_DIR / "validate.py"

# ---------------------------------------------------------------------------
# Environment variable names and non-secret defaults
# ---------------------------------------------------------------------------
ENV_DATABASE_URL: str = "DATABASE_URL"
ENV_POSTGRES_HOST: str = "POSTGRES_HOST"
ENV_POSTGRES_PORT: str = "POSTGRES_PORT"
ENV_POSTGRES_DB: str = "POSTGRES_DB"
ENV_POSTGRES_USER: str = "POSTGRES_USER"
ENV_POSTGRES_PASSWORD: str = "POSTGRES_PASSWORD"
ENV_LOG_LEVEL: str = "CHURNIQ_LOG_LEVEL"

DEFAULT_POSTGRES_HOST: str = "localhost"
DEFAULT_POSTGRES_PORT: str = "5432"
DEFAULT_POSTGRES_DB: str = "churniq"
DEFAULT_POSTGRES_USER: str = "postgres"
DEFAULT_LOG_LEVEL: str = "INFO"

# ---------------------------------------------------------------------------
# Core simulation, temporal, and business parameters (unchanged from baseline)
# Note: SQL files (02_business_analysis.sql, 03_powerbi_views.sql) and tests
# also reference these dates directly; keep them synchronized in M2+.
# ---------------------------------------------------------------------------
RANDOM_SEED: int = 42
CUSTOMER_COUNT: int = 15000
CURRENCY: str = "INR"

SIMULATION_START_DATE: date = date(2025, 1, 15)
LAST_REGISTRATION_DATE: date = date(2026, 5, 31)
EXTRACT_DATE: date = date(2026, 6, 30)
SNAPSHOT_DATE: date = date(2026, 3, 31)
HORIZON_END_DATE: date = date(2026, 6, 29)
MATURED_EXPIRY_CUTOFF_DATE: date = date(2026, 5, 30)

PREDICTION_HORIZON_DAYS: int = 90
GRACE_PERIOD_DAYS: int = 30

ACTIVITY_STREAM_BATCH_SIZE: int = 50000
CORE_INGEST_CHUNKSIZE: int = 5000
ACTIVITY_INGEST_CHUNKSIZE: int = 10000

CORE_TABLES: tuple[str, ...] = (
    "customers",
    "subscriptions",
    "support_interactions",
    "churn_events",
    "churn_labels",
    "ml_snapshot_labels",
)

EXPECTED_ROW_COUNTS: dict[str, int] = {
    "customers": 15000,
    "subscriptions": 78768,
    "customer_activity": 443315,
    "support_interactions": 9971,
    "churn_events": 4360,
    "churn_labels": 15000,
    "ml_snapshot_labels": 9489,
}

FORBIDDEN_LEAKAGE_COLUMNS: frozenset[str] = frozenset(
    {"churn_reason", "churn_date", "cancellation_status", "cancellation_date"}
)

RISK_TIER_HIGH_THRESHOLD: float = 0.60
RISK_TIER_MEDIUM_THRESHOLD: float = 0.35

SYNTHETIC_DATA_FOOTNOTE: str = (
    "Note: All data is synthetic (ChurnIQ simulation, currency: INR)."
)


@dataclass(frozen=True)
class ProjectConfig:
    """Immutable snapshot of ChurnIQ path and business configuration."""

    project_root: Path = PROJECT_ROOT
    raw_data_dir: Path = RAW_DATA_DIR
    interim_data_dir: Path = INTERIM_DATA_DIR
    processed_data_dir: Path = PROCESSED_DATA_DIR
    sql_dir: Path = SQL_DIR
    models_dir: Path = MODELS_DIR
    reports_dir: Path = REPORTS_DIR
    figures_dir: Path = FIGURES_DIR
    sql_outputs_dir: Path = SQL_OUTPUTS_DIR
    random_seed: int = RANDOM_SEED
    customer_count: int = CUSTOMER_COUNT
    snapshot_date: date = SNAPSHOT_DATE
    extract_date: date = EXTRACT_DATE
    prediction_horizon_days: int = PREDICTION_HORIZON_DAYS
    grace_period_days: int = GRACE_PERIOD_DAYS
    currency: str = CURRENCY


def get_config() -> ProjectConfig:
    """Return the immutable default ChurnIQ configuration object."""
    return ProjectConfig()
