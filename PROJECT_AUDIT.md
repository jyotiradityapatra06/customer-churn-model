# ChurnIQ — Comprehensive Repository & Engineering Audit (Phase 1)

**Project:** ChurnIQ — Customer Churn & Revenue Retention Intelligence  
**Repository Root:** `c:/PROJECTS/customer-churn-model`  
**Audit Date:** 2026-12-28  
**Scope:** Audit-only inspection of Phase 1 (synthetic music-streaming churn intelligence system). No source files, datasets, models, or database state were modified.

---

## 1. Executive Summary

ChurnIQ has a strong data engineering and analytical foundation: it implements a synthetic music-streaming customer simulation (`15,000` customers, `443,315` daily activity records, `INR` currency), schema-enforced cleaning, a normalized PostgreSQL 18 warehouse, 5 SQL business analysis queries, 5 Power BI-ready SQL views, a leakage-aware snapshot feature pipeline (`9,489` active customers at `2026-03-31`), a 3-model Scikit-learn comparison (`RandomForest` achieving `0.7720` test ROC-AUC), and `17` passing automated `pytest` checks (`10.34s`).

However, the audit identified **critical technical and portfolio-readiness gaps** that must be resolved before presenting ChurnIQ as a flagship portfolio project:

1. **Severe ML Probability Miscalibration Inflating Revenue Exposure (Confirmed):** Using `class_weight="balanced"` without post-hoc calibration shifts the mean predicted 90-day churn probability to `0.3964` against a true `0.0901` base rate (Brier score `0.1839`). Consequently, `revenue_exposure_90d_inr` totals `₹1,365,871.30`, whereas realized 90-day churned revenue (`churn_next_90d * monthly_equiv_price * 3`) is `₹311,719.14`—a **4.38× overstatement**.
2. **Survivorship Bias in SQL Support Friction Analysis (Confirmed):** `sql/02_business_analysis.sql` (`support_friction_impact`) joins all-time unresolved tickets to `churn_labels.churn` at extract, producing an inverted relationship (`0` unresolved tickets: `26.85%` churn vs. `1` unresolved ticket: `22.91%` churn), contradicting the true forward-looking signal (`0`: `8.7%`, `1`: `11.7%`, `2+`: `23.4%`).
3. **Outlier & Zero-Variance Feature Issues (Confirmed):** `activity_trend_ratio` is uncapped (max `1,786.0`, p99 `467.24`) when prior-60d minutes equal `0`, and `in_grace_at_snapshot` is constant `0` across all `9,489` snapshot rows (`days_until_expiry` min `0`, max `366`).
4. **Missing Portfolio Deliverables:** No `.pbix` Power BI file or dashboard screenshots (`powerbi/` is empty), no web application/API (`FastAPI`/UI), no deployment/Docker setup, no CI workflow, and `README.md` still reads `"Project Status: Initial setup"`.

---

## 2. Current Repository Structure

```text
customer-churn-model/
├── .env                                 # Local PostgreSQL credentials (gitignored)
├── .env.example                         # Environment variable template
├── .gitignore                           # Excludes data/*, .env, .venv/, models/*.pkl|joblib
├── Coustomer_churn_AlmostFinal.ipynb    # Legacy Telco churn notebook (34 cells; original academic work)
├── README.md                            # Outdated initial setup README
├── requirements.txt                     # Unpinned (>=) core Python dependencies
├── data/
│   ├── raw/                             # 7 immutable synthetic CSVs (gitignored)
│   ├── interim/                         # 7 cleaned CSVs matching raw row counts (gitignored)
│   └── processed/
│       └── ml_features_snapshot_2026_03_31.csv  # 9,489 x 31 ML feature matrix
├── docs/
│   ├── dataset_methodology.md           # Simulation rules, metric definitions, leakage rules
│   ├── powerbi_guide.md                 # Power BI Desktop connection & DAX guide
│   └── validation/
│       ├── validate.py                  # 24 data-integrity checks + baseline signal report
│       └── validation_report.txt        # Saved validation output (FAILED CHECKS: 0)
├── models/
│   └── churniq_best_model.joblib        # Winning RandomForest pipeline (4.3 MB, gitignored)
├── notebooks/                           # Empty
├── powerbi/
│   └── screenshots/                     # Empty (no .pbix or screenshots yet)
├── reports/
│   ├── model_metrics.csv                # 3-model CV + test evaluation table
│   ├── figures/                         # 4 diagnostic PNGs (ROC/PR, CM, FI, monthly trend)
│   └── sql_outputs/                     # 5 SQL CSV exports + ml_churn_predictions_snapshot.csv
├── sql/
│   ├── 01_schema.sql                    # Idempotent PostgreSQL 18 DDL (7 tables, 9 indexes)
│   ├── 02_business_analysis.sql         # 5 analytical queries
│   ├── 03_powerbi_views.sql             # 4 Power BI views
│   └── 04_powerbi_ml_view.sql           # 1 ML risk overview Power BI view
├── src/
│   ├── cleaning/clean_data.py           # Raw -> interim standardization & chronological sort
│   ├── database/
│   │   ├── db_connection.py             # SQLAlchemy 2.x engine factory (.env + quote_plus)
│   │   └── run_analysis.py              # Applies views + exports 5 SQL CSVs
│   ├── features/build_features.py       # Leakage-free snapshot feature engineering (<= 2026-03-31)
│   ├── ingestion/
│   │   ├── generate_churniq.py          # Synthetic data generator (seed=42, 15k customers)
│   │   └── ingest_to_postgres.py        # DDL execution + 50k-row batched activity ingestion + count check
│   ├── models/train_models.py           # 3-model training, evaluation, plotting, scoring & DB load
│   └── utils/                           # Empty
└── tests/
    ├── test_cleaning.py                 # 10 tests (raw/interim counts, types, sorting, snapshot labels)
    ├── test_features.py                 # 4 tests (shape, zero NaNs, no leakage cols, temporal bounds)
    └── test_models.py                   # 3 tests (joblib predict_proba, snapshot integrity, AUC > 0.699)
```

### Legacy, Redundant, Unused & Missing Items
- **Legacy:** `Coustomer_churn_AlmostFinal.ipynb` (34-cell academic notebook targeting `WA_Fn-UseC_-Telco-Customer-Churn.csv`, unrelated to ChurnIQ's streaming dataset; preserve attribution and keep separate from `src/`).
- **Unused / Empty:** `notebooks/`, `src/utils/`, `powerbi/screenshots/`.
- **Missing:** Power BI `.pbix` + screenshots, probability calibration pipeline, CLI entrypoint/orchestrator (`Makefile` or `run_pipeline.py`), web application/dashboard UI, Dockerfile/CI (`GitHub Actions`), `requirements-lock.txt` (or pinned versions), and updated `README.md`.

---

## 3. Current System Architecture

### End-to-End Data Flow
1. **Generation:** `src/ingestion/generate_churniq.py` -> `data/raw/*.csv` (7 tables).
2. **Cleaning:** `src/cleaning/clean_data.py` -> `data/interim/*.csv` (type enforcement, `'Unknown'` demographic fill, chronological sorting of `customer_activity`).
3. **Warehouse Load:** `src/ingestion/ingest_to_postgres.py` executes `sql/01_schema.sql` -> loads 6 core tables + streams `customer_activity` in `50,000`-row batches -> verifies `SELECT COUNT(*)`.
4. **Business Intelligence:** `src/database/run_analysis.py` applies `sql/03_powerbi_views.sql` and runs `sql/02_business_analysis.sql` -> `reports/sql_outputs/*.csv`.
5. **Feature Engineering:** `src/features/build_features.py` queries PostgreSQL (`<= 2026-03-31`) -> `data/processed/ml_features_snapshot_2026_03_31.csv`.
6. **ML Training & Scoring:** `src/models/train_models.py` trains 3 models -> saves `models/churniq_best_model.joblib`, `reports/model_metrics.csv`, `reports/figures/*.png`, `reports/sql_outputs/ml_churn_predictions_snapshot.csv`, loads `ml_churn_predictions` into PostgreSQL, and applies `sql/04_powerbi_ml_view.sql`.

### Module Dependencies & Hardcoded Assumptions
- **Entry points:** `clean_data.py`, `ingest_to_postgres.py`, `run_analysis.py`, `build_features.py`, `train_models.py` (all run via `python -m ...` from repo root).
- **Hardcoded paths & dates:** Relative paths (`Path("data/interim")`, `Path("sql/01_schema.sql")`, etc.) assume execution from repo root. Snapshot date `2026-03-31` and extract cutoff `2026-05-30` are hardcoded in `build_features.py`, `02_business_analysis.sql`, `03_powerbi_views.sql`, and tests.
- **Dataset-specific assumptions:** Plan duration/price mapping (`Annual`/`Quarterly`/`Monthly`), `30`-day grace period, `INR` currency, and `customer_activity` schema are coupled to `generate_churniq.py`.

---

## 4. Completed Features

- **Synthetic Data & Validation:** 7-table relational dataset (`15,000` customers, `78,768` subscriptions, `443,315` activity rows, `9,971` tickets, `4,360` churn events, `15,000` extract labels, `9,489` snapshot labels) with `0` failed integrity checks in `docs/validation/validate.py`.
- **PostgreSQL 18 Warehouse:** Idempotent DDL (`sql/01_schema.sql`), PK/FK/CHECK constraints, 9 B-tree indexes, URL-encoded `.env` connection factory (`db_connection.py`), and batched ingestion with row-count reconciliation.
- **SQL Analytics & Views:** 5 analytical queries (`executive_kpi_summary`, `monthly_churn_trend` using the 30-day grace denominator, `plan_renewal_churn` per expiry, `support_friction_impact`, `cohort_retention_matrix`) and 5 Power BI views.
- **Leakage-Free ML Pipeline:** `9,489 × 31` feature matrix at `2026-03-31`, 3-model comparison (`RandomForest` test ROC-AUC `0.7720`, `LogisticRegression` `0.7585`, `HistGradientBoosting` `0.7686`), 4 diagnostic PNGs, and `17` passing `pytest` tests (`10.34s`).

---

## 5. Partially Completed Features

- **Power BI Integration:** SQL views (`03_powerbi_views.sql`, `04_powerbi_ml_view.sql`) and `docs/powerbi_guide.md` exist, but no `.pbix` dashboard or screenshots exist in `powerbi/`.
- **Revenue Exposure Scoring:** `ml_churn_predictions_snapshot.csv` and `ml_churn_predictions` table are generated, but probabilities are uncalibrated (`mean=0.3964` vs. `0.0901` actual), distorting INR exposure by `4.38×`.
- **Documentation & Reproducibility:** `docs/dataset_methodology.md` and `docs/powerbi_guide.md` are solid, but `README.md` is still an initial-setup stub and `requirements.txt` lacks pinned versions.

---

## 6. Missing Features

- **ML Calibration & Threshold Optimization:** `CalibratedClassifierCV` (isotonic/sigmoid), calibration curve plot, and cost-sensitive/PR-optimized decision thresholds.
- **Full-Stack Portfolio Application:** Interactive web UI / API (e.g., FastAPI + Streamlit or lightweight HTML/JS) for customer churn risk lookup, retention ROI simulation, and live scoring.
- **Deployment & DevOps:** `Dockerfile`, `docker-compose.yml` (app + PostgreSQL), GitHub Actions CI (`pytest` + linting), and one-command pipeline runner.
- **Retention Strategy Simulation:** Quantified retention campaign ROI (intervention cost vs. expected saved INR revenue by risk tier).

---

## 7. Critical Technical Issues

| Severity | Type | Issue | Evidence / Impact |
|---|---|---|---|
| **Critical** | **Confirmed** | **Probability miscalibration inflates revenue exposure 4.38×** | `RandomForest` uses `class_weight="balanced"`; mean `predicted_churn_prob` = `0.3964` vs. actual `0.0901`, `test_brier_score` = `0.1839`. Total predicted exposure = `₹1,365,871.30` vs. realized `₹311,719.14`. |
| **High** | **Confirmed** | **Survivorship bias in SQL `support_friction_impact`** | `sql/02_business_analysis.sql` compares all-time unresolved tickets to extract churn, showing `0` tickets (`26.85%`) > `1` ticket (`22.91%`), inverting the true causal direction. |
| **Medium** | **Confirmed** | **Extreme outliers in `activity_trend_ratio`** | `build_features.py` divides by `1.0` when prior-60d minutes = `0`, producing max `1,786.0` (p99 `467.24`) instead of clipping (e.g., `[0, 5]`). |
| **Medium** | **Confirmed** | **Zero-variance feature `in_grace_at_snapshot`** | All `9,489` snapshot customers have `days_until_expiry` in `[0, 366]`, making `in_grace_at_snapshot` constant `0`. |
| **Low-Med** | **Confirmed** | **Minor preprocessing leakage & hindsight risk** | `build_features.py` imputes `age` and `avg_csat_score` medians on all `9,489` rows prior to the 80/20 split; `resolution_status` reflects extract-date status (`dataset_methodology.md` known limit). |
| **Low-Med** | **Potential Risk** | **Unpinned dependencies & relative paths** | `requirements.txt` uses `>=` (installed: `pandas==3.1.2`, `scikit-learn==1.9.1`, `SQLAlchemy==2.1.10`); scripts fail if invoked outside repo root. |

---

## 8. File-Level Findings

- `README.md`: Still says `Project Status: Initial setup` and claims data is not yet generated. Needs full rewrite with architecture, verified metrics, setup, and results.
- `requirements.txt`: Loose `>=` constraints; add a pinned `requirements-lock.txt` or exact pins for reproducibility.
- `src/database/db_connection.py`: Clean `quote_plus` URL encoding; no retry/pool-pre-ping (`pool_pre_ping=True`) or structured logging.
- `src/ingestion/ingest_to_postgres.py`: Clean batched ingestion and count reconciliation; relies on CWD-relative paths.
- `sql/02_business_analysis.sql`: `executive_kpi_summary`, `monthly_churn_trend`, `plan_renewal_churn`, and `cohort_retention_matrix` match `dataset_methodology.md`; `support_friction_impact` needs a landmark/snapshot window (`<= 2026-03-31` tickets vs. `churn_next_90d`) to eliminate survivorship bias.
- `src/features/build_features.py`: Enforces `<= 2026-03-31` cutoff and excludes forbidden columns, but should clip `activity_trend_ratio`, drop/replace constant `in_grace_at_snapshot`, and defer median imputation to `SimpleImputer` inside `train_models.py`.
- `src/models/train_models.py`: Sound `ColumnTransformer` + `StratifiedKFold` + OOF scoring, but lacks `CalibratedClassifierCV`, calibration curve diagnostic, and business-threshold optimization.
- `tests/` (`test_cleaning.py`, `test_features.py`, `test_models.py`): `17/17` passing; missing tests for `db_connection.py`, `run_analysis.py`, SQL view invariants, and probability calibration quality (Brier score).
- `Coustomer_churn_AlmostFinal.ipynb`: Legacy Telco notebook; keep untouched/archived in `notebooks/legacy/` (only when approved) with clear attribution.

---

## 9. Portfolio Readiness Assessment

- **Data Analyst Internships:** **Strong SQL & KPI rigor**, **Weak visual deliverable** — PostgreSQL schema, cohort retention, per-expiry plan analysis, and Power BI views are interview-ready, but a completed `.pbix` dashboard + screenshots and fixed `support_friction_impact` SQL are required.
- **Data Science Internships:** **Strong leakage awareness**, **Needs calibration & storytelling** — Temporal snapshot design is standout, but uncalibrated probabilities inflating INR exposure (`₹1.37M` vs `₹312k`) and missing calibration/ROI analysis would be flagged in a technical review.
- **Machine Learning Internships:** **Good baseline**, **Needs depth** — Clean `Pipeline`/`ColumnTransformer` + CV, but needs `CalibratedClassifierCV`, hyperparameter tuning (`RandomizedSearchCV` / `Optuna`), threshold tuning, and feature outlier handling.
- **Software Development Internships:** **Needs engineering polish** — Good modular `src/` layout and `pytest` coverage, but lacks CLI/logging/config centralization, CI/CD (GitHub Actions), API/web interface, and Dockerization.

---

## 10. Prioritized Phase 1 Roadmap

| Milestone | Priority | Est. Effort | Current Status | Key Problems | Proposed Solutions | Likely Files | Dependencies | Acceptance Criteria |
|---|---|---|---|---|---|---|---|---|
| **M1: Repo Cleanup & Reproducibility** | **P0** | 0.5 day | Partial | Outdated `README.md`, unpinned `requirements.txt`, CWD-dependent paths | Pin dependencies, centralize paths in `src/utils/config.py`, add structured logging & `run_pipeline.py` | `README.md`, `requirements.txt`, `src/utils/config.py`, `run_pipeline.py` | None | Fresh `.venv` reproduces full pipeline from any CWD |
| **M2: Data Quality & Leakage Prevention** | **P0** | 0.5 day | Partial | SQL `support_friction_impact` survivorship bias; `activity_trend_ratio` outliers; pre-split median imputation | Fix `02_business_analysis.sql` support query using snapshot window; clip `activity_trend_ratio`; move imputation to `SimpleImputer` | `sql/02_business_analysis.sql`, `src/features/build_features.py`, `tests/test_features.py` | M1 | Monotonic support-churn trend; `activity_trend_ratio` bounded; 0 pre-split imputation |
| **M3: ML Optimization & Calibration** | **P0** | 1 day | Partial | `class_weight="balanced"` miscalibration (`0.3964` vs `0.0901`), inflated INR exposure | Wrap winning model in `CalibratedClassifierCV` (isotonic/sigmoid); tune hyperparameters; optimize F1/cost threshold; add calibration plot | `src/models/train_models.py`, `reports/figures/`, `tests/test_models.py` | M2 | Mean predicted prob within ±1% of `0.0901`; Brier score `< 0.085`; exposure ~`₹300k–₹350k` |
| **M4: BI & Retention Strategy** | **P1** | 0.5 day | Partial | No retention ROI or campaign targeting logic | Add expected-value retention ROI table (save value vs. offer cost) by `risk_tier` & `subscription_plan` | `sql/04_powerbi_ml_view.sql`, `src/models/train_models.py`, `reports/` | M3 | Actionable retention budget & net-savings summary exported to CSV & PostgreSQL |
| **M5: Power BI Dashboard** | **P1** | 1 day | Not Started | `powerbi/` has no `.pbix` or screenshots | Build 4-page Power BI Desktop report from `vw_*` views; export screenshots to `powerbi/screenshots/` | `powerbi/ChurnIQ.pbix`, `powerbi/screenshots/*.png`, `docs/powerbi_guide.md` | M2, M4 | 4 interactive pages verified against SQL CSVs + high-res screenshots |
| **M6: Full-Stack Web App** | **P2** | 1.5 days | Not Started | No interactive API or UI | Build lightweight FastAPI + HTML/Streamlit UI for customer risk lookup, what-if scoring, and KPI explorer | `app/` (FastAPI + UI), `models/` | M3 | Local app serves live predictions & KPIs from PostgreSQL + `.joblib` |
| **M7: Testing & Deployment** | **P2** | 1 day | Partial | 17 unit tests; no CI, no DB/API tests, no Docker | Add SQL/calibration/API tests, GitHub Actions CI, `Dockerfile`, and `docker-compose.yml` | `tests/`, `.github/workflows/ci.yml`, `Dockerfile`, `docker-compose.yml` | M1–M6 | `pytest` passes in CI; `docker compose up` boots DB + app |
| **M8: GitHub & Portfolio Presentation** | **P1** | 0.5 day | Not Started | Stale `README.md`, no architecture/dashboard showcase | Rewrite `README.md` with badges, embedded charts/Power BI screenshots, methodology, and honest synthetic disclaimer | `README.md`, `docs/` | M1–M7 | Portfolio-grade `README.md` & clean Git history |

---

## 11. Recommended Starting Point

Start immediately with **M1 -> M2 -> M3** in sequence:
1. Fix the **ML probability calibration** (`CalibratedClassifierCV`) and **feature outliers/imputation** (`M2` + `M3`), because calibrated probabilities directly govern `revenue_exposure_90d_inr` in PostgreSQL (`vw_ml_risk_overview`) and any downstream Power BI dashboard (`M5`) or web app (`M6`).
2. Fix the **SQL support friction query** (`M2`) so all business metrics in `reports/sql_outputs/` and Power BI tell a statistically consistent story.

*Waiting for your approval before implementing any changes.*
