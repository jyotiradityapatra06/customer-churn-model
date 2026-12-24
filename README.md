# ChurnIQ — Customer Churn & Revenue Retention Analytics

**An End-to-End Data Analytics & Predictive Modeling Project**

<p align="center">
  <strong>Python · PostgreSQL · SQL · Scikit-learn · Power BI</strong>
</p>

---

## Overview

ChurnIQ is an end-to-end customer churn and revenue retention analytics project built around a fictional music-streaming subscription business.

The project simulates a real-world analytics workflow, transforming synthetic customer and subscription event data into actionable business insights through data engineering, SQL analytics, predictive modeling, and business intelligence.

It combines historical customer behavior analysis with machine learning to identify customers at risk of churning, understand retention patterns, and estimate potential revenue exposure.

The primary objective is to demonstrate practical data analytics skills and the ability to translate raw business data into meaningful, data-driven decisions.

## Business Objectives

- Analyze customer subscription behavior and retention trends.
- Identify key factors associated with customer churn.
- Measure revenue performance and customer lifetime behavior.
- Evaluate subscription plans based on retention performance.
- Build predictive models to identify customers at risk of churning.
- Segment customers into actionable churn-risk categories.
- Estimate potential revenue exposure associated with predicted churn.
- Prepare analytical datasets for executive-level Power BI reporting.

## Key Results & Business Metrics

The project processes a synthetic dataset containing 15,000 customers and historical subscription activity.

| Business Metric | Result |
|---|---:|
| Total Customers | 15,000 |
| Churned Customers at Extract | 3,944 |
| Current Churn Rate | 26.29% |
| Ever-Churned Customers | 4,289 |
| Total Churn Events | 4,360 |
| Win-Back Events | 416 |
| Total Cash-Basis Revenue | ₹13,005,480.05 |
| Overall ARPC | ₹867.03 |
| Stabilized Monthly Churn Rate | 3.89%–5.16% |

*Observation period: January 15, 2025 – June 30, 2026.*

## Predictive Modeling

ChurnIQ implements a leakage-free machine learning workflow to predict customer churn within a 90-day observation horizon.

### Model Evaluation

The models were trained using a snapshot of 9,489 active customers as of March 31, 2026, with a 9.01% 90-day churn rate.

Evaluation methodology:
- Stratified 80/20 train-test split.
- 5-fold stratified cross-validation.
- ROC-AUC and PR-AUC evaluation.
- Precision, Recall, F1-score, and Brier Score.
- Historical feature cutoff to prevent data leakage.

### Model Comparison

| Model | CV ROC-AUC | Test ROC-AUC | PR-AUC | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| **Random Forest** | **0.7304** | **0.7720** | 0.2354 | 0.1859 | 0.6959 | **0.2935** |
| Logistic Regression | 0.7227 | 0.7585 | 0.2178 | 0.1746 | **0.7719** | 0.2848 |
| HistGradientBoosting | 0.7175 | 0.7686 | **0.2333** | **0.1898** | 0.5906 | 0.2873 |

**Selected Model: Random Forest**

The Random Forest pipeline achieved the highest test ROC-AUC of 0.7720 and the highest F1-score among the evaluated models.

The trained model is stored locally at:

`models/churniq_best_model.joblib`

Model artifacts are excluded from Git.

### Revenue Exposure by Churn Risk

Predicted churn probabilities are used to segment customers into three risk categories.

| Risk Category | Customers | Avg. Predicted Risk | Actual Churn Rate | Revenue Exposure |
|---|---:|---:|---:|---:|
| High | 1,432 | 65.09% | 20.46% | ₹353,684.42 |
| Medium | 4,786 | 47.17% | 10.38% | ₹817,088.77 |
| Low | 3,271 | 17.47% | 1.99% | ₹195,098.11 |
| **Total** | **9,489** | — | **9.01%** | **₹1,365,871.30** |

These estimates provide a basis for prioritizing customer retention campaigns and identifying potential revenue at risk.

## Data & Methodology

All project data is synthetic and generated to simulate a fictional subscription-based music-streaming business.

| Attribute | Description |
|---|---|
| Business Domain | Music Streaming |
| Dataset Type | Synthetic |
| Customers | 15,000 |
| Observation Window | 2025-01-15 to 2026-06-30 |
| Currency | INR |
| Prediction Target | 90-Day Customer Churn |

The data generation methodology, business assumptions, metric definitions, and leakage-prevention rules are documented in:

`docs/dataset_methodology.md`

**Data integrity:** 24/24 dataset validation checks passed.

## Technical Architecture

```text
       Synthetic Historical Data
                 |
                 v
       Python Data Processing
        (Pandas / NumPy)
                 |
                 v
        Data Cleaning & Validation
                 |
                 v
       PostgreSQL 18 Warehouse
                 |
          +------+------+
          |      |      |
          v      v      v
         SQL    ML    BI Views
       Analysis Pipeline  |
          |      |       |
          |      v       |
          |  Churn Risk  |
          |  Prediction  |
          |      |       |
          +------+-------+
                 |
                 v
          Power BI Desktop
                 |
                 v
       Business Intelligence
       & Retention Insights
```

## Technology Stack

| Category | Technologies |
|---|---|
| Programming | Python 3.11 |
| Data Manipulation | Pandas, NumPy |
| Database | PostgreSQL 18 |
| Database Integration | SQLAlchemy 2.x, psycopg2 |
| Business Analytics | SQL |
| Machine Learning | Scikit-learn |
| Model Persistence | Joblib |
| Data Visualization | Matplotlib, Seaborn |
| Business Intelligence | Power BI Desktop |
| Development | Jupyter Notebook |
| Testing | Pytest |
| Configuration | Python-dotenv |

## Repository Structure

```text
customer-churn-model/
│
├── data/
│   ├── raw/
│   ├── interim/
│   └── processed/
│
├── docs/
│   ├── dataset_methodology.md
│   ├── powerbi_guide.md
│   └── validation/
│
├── notebooks/
│
├── src/
│   ├── cleaning/
│   ├── database/
│   ├── features/
│   ├── ingestion/
│   ├── models/
│   └── tests/
│
├── sql/
│   ├── 01_schema.sql
│   ├── 02_business_analysis.sql
│   ├── 03_powerbi_views.sql
│   └── 04_powerbi_ml_view.sql
│
├── models/
│
├── powerbi/
│   └── screenshots/
│
├── reports/
│   ├── figures/
│   ├── sql_outputs/
│   └── model_metrics.csv
│
├── tests/
│
├── .env.example
├── requirements.txt
└── README.md
```

## Getting Started

### Prerequisites

Install the following before running the project:

- Python 3.11
- PostgreSQL 18
- Git
- Power BI Desktop (for dashboard development)

### 1. Clone the Repository

```bash
git clone https://github.com/jyotiradityapatra06/customer-churn-model.git

cd customer-churn-model
```

### 2. Create a Virtual Environment

```powershell
python -m venv .venv

.\.venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

```powershell
Copy-Item .env.example .env
```

Update the PostgreSQL credentials in `.env`.

### 5. Create the Database

```bash
psql -U postgres -c "CREATE DATABASE churniq;"
```

### 6. Execute the Pipeline

Run the following commands from the project root:

```bash
python -m src.cleaning.clean_data

python -m src.ingestion.ingest_to_postgres

python -m src.database.run_analysis

python -m src.features.build_features

python -m src.models.train_models
```

### 7. Run Automated Tests

```bash
pytest -v
```

**Current test status: 17/17 tests passing.**

### 8. Connect Power BI

Follow `docs/powerbi_guide.md` to connect Power BI Desktop to PostgreSQL and import the analytical views:

- `vw_executive_monthly_kpis`
- `vw_customer_360`
- `vw_plan_renewal_performance`
- `vw_cohort_retention`
- `vw_ml_risk_overview`

## Model Diagnostics

Generated model evaluation visualizations are available in `reports/figures/`.

| Visualization | File |
|---|---|
| ROC & Precision-Recall Curves | `roc_pr_curves.png` |
| Best Model Confusion Matrix | `confusion_matrix_best.png` |
| Top 15 Predictive Features | `feature_importance_top15.png` |
| Monthly Churn vs. Win-Backs | `monthly_churn_vs_winbacks.png` |

## Testing & Validation

The project includes automated tests and dataset integrity checks covering:

- Data cleaning and schema validation.
- Feature engineering and historical cutoff enforcement.
- Model training and evaluation.
- Dataset integrity and consistency.
- Pipeline reliability.

| Validation | Status |
|---|---:|
| Dataset Integrity Checks | 24/24 Passed |
| Automated Pytest Checks | 17/17 Passed |

## Important Notes & Limitations

- All customer records, subscription events, and revenue figures are synthetic.
- Model performance reflects the simulated dataset and should not be interpreted as real-world business performance.
- Revenue exposure represents estimated revenue associated with predicted churn risk, not guaranteed financial loss.
- Predictive performance may change with different datasets, business assumptions, and deployment environments.
- The trained model artifact and generated datasets are not committed to the repository.
- Power BI dashboard availability should be verified against the actual `.pbix` deliverable.

## Future Improvements

- Develop a fully interactive executive Power BI dashboard.
- Introduce automated model monitoring and performance tracking.
- Implement scheduled data ingestion and model retraining.
- Add customer-level retention recommendations.
- Evaluate model calibration and business-focused decision thresholds.
- Explore customer lifetime value (CLV) and retention campaign optimization.

## Author

**Jyotiraditya Patra**

Computer Science & Engineering Student | Aspiring Data Analyst

- GitHub: [@jyotiradityapatra06](https://github.com/jyotiradityapatra06)

---

*ChurnIQ — Turning customer behavior into actionable retention intelligence.*
