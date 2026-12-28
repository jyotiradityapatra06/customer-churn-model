# ChurnIQ — Phase 1, Milestone 1 Implementation Report

**Milestone:** M1 — Repository Cleanup, Configuration & Reproducibility  
**Date:** 2026-12-28  
**Branch:** `main` (HEAD `9b51eb5`, no commits or pushes performed)

---

## 1. Executive Summary

Milestone 1 transformed ChurnIQ into a modular, CWD-independent, reproducibly configured Python project while preserving all existing business logic, dataset methodology, feature definitions, SQL queries, model behavior, and serialized artifacts.

- Centralized all paths, environment variable names, and unchanged simulation/business constants in `src/utils/config.py`.
- Introduced credential-redacting structured logging in `src/utils/logging_config.py`.
- Refactored `db_connection.py`, `clean_data.py`, `ingest_to_postgres.py`, `run_analysis.py`, `build_features.py`, and `train_models.py` to use centralized config and structured logging.
- Added `run_pipeline.py` with `--dry-run`, `--stage`, `--all`, `--force`, and `--log-level`, verified from outside the repository root.
- Archived the legacy academic Telco notebook to `notebooks/legacy/` (content preserved).
- Created `requirements-lock.txt` and `requirements-dev.txt` using exact verified versions from `.venv`.
- Updated `README.md`, `.env.example`, `.gitignore`, and added `docs/architecture.md`.
- Expanded automated tests from `17` to **`25` passing tests** (`2.86s`).

---

## 2. Baseline Test Results

- **Git Status (Pre-M1):** Branch `main`, up to date with `origin/main` (`9b51eb5`), 1 untracked file (`PROJECT_AUDIT.md`).
- **Python Version:** `Python 3.11.9` (`.venv`).
- **Baseline Test Suite (`pytest -v`):** **`17 passed in 3.02s`** (`test_cleaning.py`: 10, `test_features.py`: 4, `test_models.py`: 3).
- **Baseline Model Metrics (`reports/model_metrics.csv`):**
  - `RandomForest`: CV ROC-AUC `0.7304 ± 0.0143`, Test ROC-AUC `0.772`, Test PR-AUC `0.2354`, Test Brier `0.1839`
  - `LogisticRegression`: CV ROC-AUC `0.7227 ± 0.0134`, Test ROC-AUC `0.7585`, Test PR-AUC `0.2178`, Test Brier `0.2103`
  - `HistGradientBoosting`: CV ROC-AUC `0.7175 ± 0.0147`, Test ROC-AUC `0.7686`, Test PR-AUC `0.2333`, Test Brier `0.1632`
- **Baseline KPI Summary (`reports/sql_outputs/executive_kpi_summary.csv`):** `15,000` customers, `3,944` extract churned (`26.29%`), `4,289` ever churned (`28.59%`), `4,360` churn events, `416` win-backs (`9.54%`), `₹13,005,480.05` cash revenue, `₹867.03` ARPC.
- **PostgreSQL `.env` Check:** Confirmed keys present (`POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`) without exposing values.

---

## 3. Files Created

- `src/utils/config.py`
- `src/utils/logging_config.py`
- `run_pipeline.py`
- `requirements-lock.txt`
- `requirements-dev.txt`
- `docs/architecture.md`
- `docs/development/M1_IMPLEMENTATION_REPORT.md`
- `tests/test_config_and_pipeline.py`

---

## 4. Files Modified

- `src/database/db_connection.py` — Uses `ENV_FILE_PATH`, config env var names/defaults, `pool_pre_ping=True`, and missing-password warning.
- `src/cleaning/clean_data.py` — Uses `RAW_DATA_DIR`/`INTERIM_DATA_DIR` and structured logging with row counts and elapsed duration.
- `src/ingestion/ingest_to_postgres.py` — Uses config paths/batch sizes and structured logging.
- `src/database/run_analysis.py` — Uses config SQL paths/output dir and structured logging.
- `src/features/build_features.py` — Uses config `SNAPSHOT_DATE`, `FEATURES_SNAPSHOT_PATH`, `FORBIDDEN_LEAKAGE_COLUMNS`, and structured logging.
- `src/models/train_models.py` — Uses config paths, `RANDOM_SEED`, risk thresholds, footnote, and structured logging.
- `requirements.txt` — Cleaned to direct runtime dependencies with Python `3.11.x` note.
- `requirements-lock.txt` / `requirements-dev.txt` — Exact verified versions from `.venv`.
- `.env.example` — Added `CHURNIQ_LOG_LEVEL=INFO`.
- `.gitignore` — Added `*.log` and `logs/`.
- `README.md` — Rewritten to accurately reflect current Phase 1 M1 status, limitations, setup, and roadmap.

---

## 5. Files Moved

- `Coustomer_churn_AlmostFinal.ipynb` -> `notebooks/legacy/Coustomer_churn_AlmostFinal.ipynb` (original content and attribution preserved; zero runtime references found).

---

## 6. Configuration Architecture

`src/utils/config.py` computes `PROJECT_ROOT = Path(__file__).resolve().parents[2]` and exposes:
- Directory and artifact `Path` constants (independent of CWD, Windows/Linux compatible).
- Environment variable name constants and non-secret defaults.
- Preserved business/simulation parameters (`RANDOM_SEED=42`, `CUSTOMER_COUNT=15000`, `SNAPSHOT_DATE=2026-03-31`, `EXTRACT_DATE=2026-06-30`, `PREDICTION_HORIZON_DAYS=90`, `GRACE_PERIOD_DAYS=30`, `CURRENCY="INR"`).
- Immutable `ProjectConfig` frozen dataclass via `get_config()`.
- Cross-layer SQL/test date dependencies documented in `docs/architecture.md`.

---

## 7. Dependency Management Decisions

- Captured **exact verified versions** directly from `.venv` (`pandas==3.1.2`, `numpy==2.4.6`, `scikit-learn==1.9.1`, `scipy==1.17.1`, `joblib==1.6.0`, `SQLAlchemy==2.1.10`, `psycopg2-binary==2.9.13`, `python-dotenv==1.2.4`, `matplotlib==3.11.2`, `seaborn==0.13.2`, `pytest==9.2.0`, `jupyter==1.1.1`).
- Excluded unrelated local Jupyter/tooling transitive packages from `requirements-lock.txt`.
- Did not upgrade any packages or alter the active `.venv`.

---

## 8. Pipeline Runner Usage

```powershell
python run_pipeline.py --help
python run_pipeline.py --dry-run
python run_pipeline.py --stage clean
python run_pipeline.py --stage analyze
python run_pipeline.py --stage features
python run_pipeline.py --stage train --force
python run_pipeline.py --all --force
```

Destructive stages (`generate`, `ingest`, `train`) require `--force` and exit with code `2` without it. Execution uses `sys.executable` with `cwd=PROJECT_ROOT` and `PYTHONPATH=PROJECT_ROOT`, so invoking by absolute path from any directory works reliably.

---

## 9. Security Improvements

- Confirmed `.env` is ignored by Git and contains no tracked secrets.
- Added `SecretRedactingFilter` to `src/utils/logging_config.py` to mask `POSTGRES_PASSWORD` values and `postgresql://user:pass@` URL credentials in all emitted logs.
- Added `*.log` and `logs/` to `.gitignore`.
- Documented `CHURNIQ_LOG_LEVEL` in `.env.example` with placeholder credentials only.

---

## 10. Before-and-After Test Results

| Run | Collected | Passed | Failed | Duration |
|---|---:|---:|---:|---:|
| Baseline (Pre-M1) | 17 | 17 | 0 | 3.02s |
| Post-M1 | 25 | 25 | 0 | 2.86s |

---

## 11. Commands Executed & Outcomes

1. `git status; git log -n 5 --oneline; .\.venv\Scripts\python.exe --version` -> Exit `0` (`Python 3.11.9`).
2. `.\.venv\Scripts\python.exe -m pytest -v` (baseline) -> Exit `0` (`17 passed in 3.02s`).
3. `.\.venv\Scripts\python.exe -m pytest -v` (post-M1) -> Exit `0` (`25 passed in 2.86s`).
4. `Push-Location $env:TEMP; C:\PROJECTS\customer-churn-model\.venv\Scripts\python.exe C:\PROJECTS\customer-churn-model\run_pipeline.py --dry-run; Pop-Location` -> Exit `0` (correctly showed `READY` for 6 stages and `BLOCKED` for `validate` expecting flat `data/customers.csv`).

---

## 12. Known Limitations & Blockers

- `docs/validation/validate.py` expects CSVs directly under `data/` rather than `data/raw/`, so `run_pipeline.py --stage validate` reports a clear prerequisite error unless run against a flat `data/` directory.
- Methodological issues identified in `PROJECT_AUDIT.md` (uncalibrated `class_weight="balanced"` probabilities, `support_friction_impact` survivorship bias, uncapped `activity_trend_ratio`, zero-variance `in_grace_at_snapshot`, pre-split median imputation) were **intentionally preserved** for **M2** and **M3**.

---

## 13. Unverified Acceptance Criteria

- **Fresh virtual environment install test:** `requirements-lock.txt` was captured from the active `.venv` but was **not** installed into a separate fresh virtual environment in this run.
- **Full end-to-end pipeline rerun (`--all --force`):** Intentionally **not** executed to avoid overwriting existing datasets, resetting the user's PostgreSQL database, or retraining/overwriting `models/churniq_best_model.joblib`.

---

## 14. Git Diff Summary

```text
 .env.example                        |    5 +-
 .gitignore                          |    4 +
 Coustomer_churn_AlmostFinal.ipynb   | 1786 -----------------------------------
 README.md                           |  173 +++-
 requirements.txt                    |   13 +-
 src/cleaning/clean_data.py          |   15 +-
 src/database/db_connection.py       |   49 +-
 src/database/run_analysis.py        |   21 +-
 src/features/build_features.py      |   24 +-
 src/ingestion/ingest_to_postgres.py |   61 +-
 src/models/train_models.py          |   59 +-
 11 files changed, 301 insertions(+), 1909 deletions(-)
```
Untracked additions: `PROJECT_AUDIT.md`, `docs/architecture.md`, `docs/development/`, `notebooks/legacy/Coustomer_churn_AlmostFinal.ipynb`, `requirements-dev.txt`, `requirements-lock.txt`, `run_pipeline.py`, `src/utils/`, `tests/test_config_and_pipeline.py`.

---

## 15. Recommended Commit Message

```text
chore(m1): centralize config, add structured logging, lock deps, and pipeline runner
```

---

## 16. Milestone 1 Acceptance Checklist

- [x] Baseline git status, Python version, metrics, and tests recorded
- [x] Legacy notebook moved to `notebooks/legacy/` with content preserved
- [x] Centralized `src/utils/config.py` using `pathlib.Path` relative to project root
- [x] Structured credential-redacting logging in `src/utils/logging_config.py`
- [x] Python pipeline modules refactored without altering business/ML logic
- [x] `requirements.txt`, `requirements-lock.txt`, and `requirements-dev.txt` created from verified versions
- [x] `run_pipeline.py` created with `--dry-run`, `--stage`, `--all`, and `--force` guardrails
- [x] `run_pipeline.py --dry-run` verified from outside repository root (`EXIT_CODE=0`)
- [x] `README.md`, `.env.example`, `.gitignore`, and `docs/architecture.md` updated
- [x] All `25` pytest tests passing (`2.86s`)
- [x] No commits or pushes performed
- [ ] Fresh-venv install validation (not run — noted in Section 13)
- [ ] End-to-end isolated DB rerun (not run — noted in Section 13)
