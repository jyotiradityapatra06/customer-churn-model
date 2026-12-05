# ChurnIQ — Customer Churn & Revenue Retention Analytics

**Project Status:** Initial setup

## Project Purpose

ChurnIQ is an end-to-end customer churn and revenue retention analytics portfolio project. It is designed to demonstrate practical data analytics and predictive modeling workflows: ingesting historical customer and subscription events, cleaning and transforming data in Python, storing structured tables in PostgreSQL, running SQL-based business analysis, predicting churn risk with Scikit-learn, and presenting executive insights in Power BI.

## Dataset Notice

> **Note:** The dataset for this project is **synthetic** and is being generated separately. It is not included in the repository yet, and its generation methodology and assumptions will be documented in `docs/` once available.

## Planned Technology Stack

- **Data Processing & Ingestion:** Python, Pandas, NumPy (simulated historical event ingestion)
- **Database & Storage:** PostgreSQL, SQLAlchemy, psycopg2
- **Business Analysis:** SQL
- **Predictive Modeling:** Scikit-learn
- **Visualization & BI:** Power BI, Jupyter Notebooks, Matplotlib / Seaborn
- **Testing & Configuration:** pytest, python-dotenv

## Planned Architecture

```text
Simulated Historical Events / Synthetic Raw Data (data/raw/)
        │
        ▼
Python Ingestion & Cleaning Pipeline (src/ingestion/, src/cleaning/)
        │
        ▼
PostgreSQL Analytics Warehouse (src/database/, sql/)
        │
        ├──► SQL Business & Retention Analysis (sql/)
        │
        ├──► Feature Engineering & Churn Prediction (src/features/, models/)
        │
        └──► Power BI Interactive Dashboards (powerbi/)
```

## Repository Structure

```text
ChurnIQ/
├── data/
│   ├── raw/            # Immutable raw datasets (excluded from Git)
│   ├── interim/        # Intermediate transformed data
│   └── processed/      # Clean, analysis-ready datasets
├── notebooks/          # Exploratory analysis and prototyping notebooks
├── src/
│   ├── ingestion/      # Simulated historical event ingestion scripts
│   ├── cleaning/       # Data validation and cleaning modules
│   ├── features/       # Feature engineering for churn modeling
│   ├── database/       # PostgreSQL connection and loading utilities
│   └── utils/          # Shared helper functions and configuration
├── sql/                # Schema definitions and business analysis queries
├── powerbi/
│   └── screenshots/    # Power BI report files and dashboard exports
├── models/             # Trained Scikit-learn model artifacts
├── reports/            # Generated summaries and analytical outputs
├── docs/               # Data dictionary, methodology, and architecture notes
└── tests/              # Unit and data quality tests
```

## Setup (Upcoming)

Environment setup, dependency installation, and PostgreSQL configuration will be completed in the next phase.
