# ChurnIQ — Milestone 1 Final Verification Report

**Milestone:** M1 — Repository Cleanup, Configuration & Reproducibility  
**Date:** 2026-12-28  
**Branch:** `main` (HEAD `9b51eb5`, no commits or pushes performed)

---

## 1. Verification Summary

| Check | Status | Result |
|---|---|---|
| `docs/validation/validate.py` compatibility | **PASSED** | Fixed to resolve `data/raw/` by default (optional CLI dir arg); **`FAILED CHECKS: 0`** |
| Fresh isolated Python 3.11.9 venv (`requirements-lock.txt`) | **PASSED** | `PIP_INSTALL_EXIT=0`, `pip check`: `No broken requirements found.` |
| Major dependency imports in fresh venv | **PASSED** | `ALL_IMPORTS_OK` (`pandas`, `numpy`, `sklearn`, `scipy`, `joblib`, `sqlalchemy`, `psycopg2`, `dotenv`, `matplotlib`, `seaborn`, `pytest`) |
| Automated `pytest -v` (active `.venv` & fresh venv) | **PASSED** | **`28 passed`** (`2.99s` active, `4.21s` fresh isolated venv) |
| `run_pipeline.py` safety & outside-CWD execution | **PASSED** | All 7 stages `READY` in `--dry-run` from `$env:TEMP` (`EXIT_CODE=0`); fail-fast & `--force` verified |
| Final Git diff review | **PASSED** | Zero ML/SQL/data-methodology changes; legacy notebook preserved; no secrets staged |
| Isolated end-to-end DB + output pipeline rerun | **UNVERIFIED** | Existing scripts read fixed `config.py` output paths; no refactor performed per Task 4 |

---

## 2. Validation Script Results (`docs/validation/validate.py`)

- **Root cause:** `validate.py` hardcoded `pd.read_csv(f"data/{n}.csv")` because `generate_churniq.py` defaults to `--out data`, whereas this repository stores raw CSVs in `data/raw/`.
- **Minimal fix applied:** Updated lines 1–9 of `docs/validation/validate.py` to default to `<PROJECT_ROOT>/data/raw/` when present (falling back to `./data/` or an optional `sys.argv[1]` directory). Zero validation rules or calculations were altered.
- **Pipeline runner update:** Updated the `validate` stage prerequisite in `run_pipeline.py` from `data/customers.csv` to all 7 raw CSVs under `data/raw/`.
- **Actual run output (`.venv\Scripts\python.exe docs\validation\validate.py`):**
  - All 24 integrity checks: **`PASS` (`violations=0`)**
  - **`FAILED CHECKS: 0`**
  - Rows: `{'c': 15000, 's': 78768, 'a': 443315, 't': 9971, 'e': 4360, 'ml': 9489}`
  - `churn at extract 0.263 | ever churned 0.286 | ml 90d rate 0.09`
  - `logistic AUC 0.699 | forest AUC 0.675`
  - Monthly churn sample: `2025-07: 0.051`, `2025-09: 0.047`, `2025-11: 0.041`, `2026-01: 0.043`, `2026-03: 0.051`, `2026-05: 0.041`

---

## 3. Fresh Environment Installation Results

- Created temporary isolated venv at `%TEMP%\churniq_m1_verify_venv` (`Python 3.11.9`); did **not** modify `.venv`.
- Installed `requirements-lock.txt` (includes both runtime and dev/test dependencies): **`PIP_INSTALL_EXIT=0`**.
- Note: An initial `--quiet` invocation exceeded 180s while downloading large Jupyter wheels (`jupyterlab-4.7.0`, `notebook-7.7.0`); re-running with `--no-input --prefer-binary` completed cleanly from cached wheels.
- Temporary venv was removed after verification.

---

## 4. Dependency Compatibility Results

- `pip check`: **`No broken requirements found.` (`PIP_CHECK_EXIT=0`)**
- Import test (`pandas`, `numpy`, `sklearn`, `scipy`, `joblib`, `sqlalchemy`, `psycopg2`, `dotenv`, `matplotlib`, `seaborn`, `pytest`): **`ALL_IMPORTS_OK` (`IMPORT_EXIT=0`)**

---

## 5. Final Automated Test Results

- Active `.venv`: **`28 passed in 2.99s`**
- Fresh isolated venv: **`28 passed in 4.21s`** (`PYTEST_EXIT=0`)
- Test breakdown: `test_cleaning.py` (10), `test_config_and_pipeline.py` (11 — including 3 new safety regression tests), `test_features.py` (4), `test_models.py` (3).

---

## 6. Pipeline Safety Verification

Added 3 regression tests in `tests/test_config_and_pipeline.py`:
- `test_pipeline_dry_run_never_invokes_subprocess` — Confirms `--dry-run` is strictly read-only.
- `test_pipeline_stops_on_failed_stage_and_propagates_exit_code` — Confirms a failing stage halts immediately (only 1 call) and propagates its exact non-zero exit code.
- `test_pipeline_reports_missing_prerequisites_with_nonzero_exit` — Confirms missing `.env` returns exit code `1`.

Also confirmed:
- Destructive stages (`generate`, `ingest`, `train`) exit with code `2` without `--force`.
- Executing `run_pipeline.py --dry-run` from `$env:TEMP` by absolute path exits `0` and shows all 7 stages **`READY`**.
- Credential redaction filter masks `POSTGRES_PASSWORD` and PostgreSQL URI passwords in emitted logs.

---

## 7. End-to-End Execution Status

- **Status:** **UNVERIFIED (by design / non-destructive guardrail)**
- **Exact blocker:** `src/utils/config.py` exposes fixed module-level output paths (`RAW_DATA_DIR`, `INTERIM_DATA_DIR`, `PROCESSED_DATA_DIR`, `MODELS_DIR`, `REPORTS_DIR`) without temporary-directory/test-DB CLI overrides. Running `--all --force` would overwrite existing datasets, reset the `churniq` PostgreSQL database, and retrain/overwrite `models/churniq_best_model.joblib`. Per Task 4, no major refactor was performed solely for this check.

---

## 8. Remaining Blockers

- None blocking **Milestone 1** closure.
- Methodological items from `PROJECT_AUDIT.md` remain intentionally queued for **M2** (SQL support friction survivorship bias, `activity_trend_ratio` clipping, `in_grace_at_snapshot` zero variance, pre-split median imputation) and **M3** (probability calibration for `revenue_exposure_90d_inr`).

---

## 9. Git Diff Summary

```text
 .env.example                        |    5 +-
 .gitignore                          |    4 +
 Coustomer_churn_AlmostFinal.ipynb   | 1786 -----------------------------------
 README.md                           |  173 +++-
 docs/validation/validate.py         |   10 +-
 requirements.txt                    |   13 +-
 src/cleaning/clean_data.py          |   15 +-
 src/database/db_connection.py       |   49 +-
 src/database/run_analysis.py        |   21 +-
 src/features/build_features.py      |   24 +-
 src/ingestion/ingest_to_postgres.py |   61 +-
 src/models/train_models.py          |   59 +-
 12 files changed, 309 insertions(+), 1911 deletions(-)
```
Untracked additions: `PROJECT_AUDIT.md`, `docs/architecture.md`, `docs/development/`, `notebooks/legacy/Coustomer_churn_AlmostFinal.ipynb`, `requirements-dev.txt`, `requirements-lock.txt`, `run_pipeline.py`, `src/utils/`, `tests/test_config_and_pipeline.py`.

Confirmed:
- Zero changes to ML algorithms, model parameters, feature definitions, or SQL queries.
- Legacy academic notebook moved intact to `notebooks/legacy/`.
- No credentials or `.env` staged.

---

## 10. Final Acceptance Checklist

- [x] `validate.py` works with `data/raw/` and passes (`FAILED CHECKS: 0`)
- [x] `requirements-lock.txt` installs cleanly in fresh isolated Python 3.11.9 venv
- [x] `pip check` reports no broken requirements
- [x] All major project imports succeed in fresh venv
- [x] Full `pytest -v` passes (`28 passed`) in both `.venv` and fresh venv
- [x] `run_pipeline.py` safety checks & outside-CWD `--dry-run` pass (all 7 stages `READY`)
- [x] Final Git diff reviewed; no unintended logic/data/SQL changes; no commits made
- [ ] Isolated end-to-end DB + output pipeline rerun *(explicitly UNVERIFIED — documented in Section 7)*

---

## 11. Recommended Git Commit Message

```text
chore(m1): finalize config, logging, lockfile verification, and validate.py path fix
```
