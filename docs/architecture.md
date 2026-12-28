# ChurnIQ System Architecture (Phase 1 — Milestone 1)

This document describes the **actual current architecture** of ChurnIQ. Future milestones (calibration, Power BI `.pbix`, web app, Docker/CI) are intentionally excluded from the implemented diagram.

## High-Level Data Flow

```mermaid
flowchart TD
    GEN["src/ingestion/generate_churniq.py<br/>(synthetic generator, seed=42)"] --> RAW["data/raw/*.csv<br/>(7 immutable tables)"]
    RAW --> CLEAN["src/cleaning/clean_data.py"]
    CLEAN --> INTERIM["data/interim/*.csv<br/>(standardized & sorted)"]
    INTERIM --> INGEST["src/ingestion/ingest_to_postgres.py<br/>+ sql/01_schema.sql"]
    INGEST --> PG[("PostgreSQL 18<br/>churniq database")]
    PG --> SQL["src/database/run_analysis.py<br/>+ sql/02_business_analysis.sql<br/>+ sql/03_powerbi_views.sql"]
    SQL --> SQLOUT["reports/sql_outputs/*.csv"]
    PG --> FEAT["src/features/build_features.py<br/>(cutoff <= 2026-03-31)"]
    FEAT --> PROC["data/processed/<br/>ml_features_snapshot_2026_03_31.csv"]
    PROC --> TRAIN["src/models/train_models.py"]
    TRAIN --> MODEL["models/churniq_best_model.joblib"]
    TRAIN --> REPORTS["reports/model_metrics.csv<br/>reports/figures/*.png<br/>ml_churn_predictions_snapshot.csv"]
    TRAIN --> MLVIEW["PostgreSQL table:<br/>ml_churn_predictions<br/>+ sql/04_powerbi_ml_view.sql"]
    CFG["src/utils/config.py & logging_config.py"] -.-> CLEAN
    CFG -.-> INGEST
    CFG -.-> SQL
    CFG -.-> FEAT
    CFG -.-> TRAIN
    RUNNER["run_pipeline.py"] -.-> GEN
    RUNNER -.-> CLEAN
    RUNNER -.-> INGEST
    RUNNER -.-> SQL
    RUNNER -.-> FEAT
    RUNNER -.-> TRAIN
```

## Module Responsibilities

| Module | Responsibility | Primary Inputs | Primary Outputs |
|---|---|---|---|
| `src/utils/config.py` | Root-relative `pathlib.Path` constants, env variable names, and unchanged business/simulation defaults | Repository layout | Immutable config constants / `ProjectConfig` |
| `src/utils/logging_config.py` | Structured stdout logger with timestamp, level, module name, and credential redaction | `CHURNIQ_LOG_LEVEL` | Configured `logging.Logger` |
| `src/ingestion/generate_churniq.py` | Generates 7 synthetic relational CSV tables (`15,000` customers, `INR`) | CLI flags (`--customers`, `--seed`, `--out`) | `data/raw/*.csv` |
| `src/cleaning/clean_data.py` | Enforces types, fills blank demographics with `'Unknown'`, sorts `customer_activity` chronologically | `data/raw/*.csv` | `data/interim/*.csv` |
| `src/database/db_connection.py` | Loads `.env` from `PROJECT_ROOT`, URL-encodes credentials, provides SQLAlchemy 2.x engine with `pool_pre_ping=True` | `.env` / environment | `Engine`, server version |
| `src/ingestion/ingest_to_postgres.py` | Applies `sql/01_schema.sql`, ingests 6 core tables, streams `customer_activity` in `50,000`-row batches, reconciles row counts | `data/interim/*.csv`, `sql/01_schema.sql` | 7 PostgreSQL tables |
| `src/database/run_analysis.py` | Applies `sql/03_powerbi_views.sql` and executes named queries in `sql/02_business_analysis.sql` | PostgreSQL tables, SQL scripts | 4 SQL views, 5 CSVs in `reports/sql_outputs/` |
| `src/features/build_features.py` | Builds leakage-aware `9,489 × 31` feature matrix strictly up to `2026-03-31` | PostgreSQL tables | `data/processed/ml_features_snapshot_2026_03_31.csv` |
| `src/models/train_models.py` | Trains/compares 3 Scikit-learn pipelines, generates diagnostic PNGs, scores snapshot revenue exposure, updates DB | `ml_features_snapshot_2026_03_31.csv` | `.joblib` model, metrics CSV, 4 PNGs, `ml_churn_predictions`, `vw_ml_risk_overview` |
| `run_pipeline.py` | Orchestrates stages via `argparse`, enforces prerequisite checks, `--dry-run`, and `--force` safety guardrails | CLI flags | Subprocess execution & exit codes |

## Hardcoded Date Dependencies Across Layers

Centralized Python constants live in `src/utils/config.py`. The following non-Python files also reference these dates directly and must stay synchronized if simulation windows change in future milestones:

- `sql/02_business_analysis.sql` (`2025-03-01`, `2026-06-01`, `2026-05-30` matured expiry cutoff)
- `sql/03_powerbi_views.sql` (`2025-02-01`, `2026-06-01`, `2026-05-30`)
- `tests/test_cleaning.py` (`2026-03-31`, `2026-06-29`)
- `docs/validation/validate.py` (`2026-06-30`, `2025-07-01`, `2026-06-01`)

## Legacy Artifacts

- `notebooks/legacy/Coustomer_churn_AlmostFinal.ipynb`: Preserved 34-cell academic telecom churn notebook (`WA_Fn-UseC_-Telco-Customer-Churn.csv`). Not part of the ChurnIQ runtime pipeline.
