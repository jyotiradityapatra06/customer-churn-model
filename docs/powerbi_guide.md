# ChurnIQ Power BI Desktop Connection & Dashboard Guide

> **Dataset Notice:** All data in `churniq` is **synthetic** (simulated music-streaming company, window `2025-01-15` to `2026-06-30`, currency `INR`).

## 1. Connecting Power BI Desktop to PostgreSQL 18

1. Open **Power BI Desktop** -> **Get Data** -> **Database** -> **PostgreSQL database**.
2. Enter:
   - **Server:** `localhost:5432`
   - **Database:** `churniq`
   - **Data Connectivity mode:** `Import` (recommended for fast in-memory DAX).
3. Authenticate with your PostgreSQL credentials (matching `.env`).
4. In the **Navigator**, select the 5 analytical views:
   - `vw_executive_monthly_kpis`
   - `vw_customer_360`
   - `vw_plan_renewal_performance`
   - `vw_cohort_retention`
   - `vw_ml_risk_overview`

## 2. Recommended Data Model Relationships

- Keep `vw_executive_monthly_kpis`, `vw_plan_renewal_performance`, and `vw_cohort_retention` as standalone aggregated tables (no many-to-many joins needed).
- Link `vw_customer_360[customer_id]` **1 : 0..1** to `vw_ml_risk_overview[customer_id]` (or use `vw_ml_risk_overview` directly for the ML Risk page).

## 3. Recommended Dashboard Pages & DAX Measures

### Page 1: Executive Churn & Revenue Overview
- **Source:** `vw_executive_monthly_kpis` & `vw_customer_360`
- **Visuals:** KPI cards (Total Customers, Extract Churn Rate %, Cash Revenue INR, ARPC INR), dual-axis line/bar chart for Monthly Churn Rate (%) vs. Win-Back Events.
- **DAX Measures:**
  ```dax
  Extract Churn Rate % = AVERAGE(vw_customer_360[churn_at_extract]) * 100
  Total Cash Revenue (INR) = SUM(vw_customer_360[lifetime_cash_revenue_inr])
  ```

### Page 2: Plan, Auto-Renew & Cohort Retention
- **Source:** `vw_plan_renewal_performance` & `vw_cohort_retention`
- **Visuals:** Clustered bar chart comparing `renewal_churn_rate_pct` by `subscription_plan` and `auto_renew`; conditional-formatted Matrix of `cohort_year_month` (rows) × `months_since_registration` (columns) showing `retention_rate_pct`.

### Page 3: Support Friction & Customer 360
- **Source:** `vw_customer_360`
- **Visuals:** Churn rate by `unresolved_tickets` bucket (`0`, `1`, `2+`), scatter/bar of `avg_csat_score` vs. churn, slicers for `city`, `customer_segment`, and `subscription_source`.

### Page 4: ML 90-Day Churn Risk & Revenue Exposure
- **Source:** `vw_ml_risk_overview`
- **Visuals:** Donut/bar of customers & `revenue_exposure_90d_inr` by `risk_tier` (`High`, `Medium`, `Low`), top at-risk customer table sorted by `revenue_exposure_90d_inr` descending.
- **DAX Measures:**
  ```dax
  Total 90D Revenue Exposure (INR) = SUM(vw_ml_risk_overview[revenue_exposure_90d_inr])
  High Risk Customers = CALCULATE(COUNTROWS(vw_ml_risk_overview), vw_ml_risk_overview[risk_tier] = "High")
  ```
