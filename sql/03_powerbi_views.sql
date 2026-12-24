-- ChurnIQ Phase 3: Reusable PostgreSQL 18 Views for Power BI Desktop
-- All views adhere to docs/dataset_methodology.md metric definitions.

CREATE OR REPLACE VIEW vw_executive_monthly_kpis AS
WITH months AS (
    SELECT gs::date AS month_start
    FROM generate_series('2025-02-01'::date, '2026-06-01'::date, '1 month'::interval) AS gs
),
at_risk_base AS (
    SELECT
        m.month_start,
        COUNT(DISTINCT s.customer_id) AS at_risk_customers
    FROM months m
    JOIN subscriptions s
      ON s.subscription_start_date < m.month_start
     AND (s.subscription_expiry_date + INTERVAL '30 days')::date >= m.month_start
    GROUP BY m.month_start
),
monthly_churns AS (
    SELECT
        DATE_TRUNC('month', churn_date)::date AS month_start,
        COUNT(*) AS churn_events
    FROM churn_events
    GROUP BY DATE_TRUNC('month', churn_date)::date
),
monthly_winbacks AS (
    SELECT
        DATE_TRUNC('month', reactivation_date)::date AS month_start,
        COUNT(*) AS winback_events
    FROM churn_events
    WHERE reactivation_date IS NOT NULL
    GROUP BY DATE_TRUNC('month', reactivation_date)::date
),
monthly_revenue AS (
    SELECT
        DATE_TRUNC('month', transaction_date)::date AS month_start,
        ROUND(SUM(actual_amount_paid), 2) AS cash_revenue_inr,
        COUNT(DISTINCT customer_id) AS paying_customers
    FROM subscriptions
    GROUP BY DATE_TRUNC('month', transaction_date)::date
)
SELECT
    m.month_start,
    TO_CHAR(m.month_start, 'YYYY-MM') AS year_month,
    COALESCE(b.at_risk_customers, 0) AS at_risk_customers,
    COALESCE(mc.churn_events, 0) AS churn_events,
    ROUND(
        100.0 * COALESCE(mc.churn_events, 0) / NULLIF(b.at_risk_customers, 0),
        2
    ) AS monthly_churn_rate_pct,
    COALESCE(mw.winback_events, 0) AS winback_events,
    COALESCE(mr.cash_revenue_inr, 0.00) AS cash_revenue_inr,
    COALESCE(mr.paying_customers, 0) AS paying_customers,
    ROUND(
        COALESCE(mr.cash_revenue_inr, 0.00) / NULLIF(mr.paying_customers, 0),
        2
    ) AS monthly_arpc_inr
FROM months m
LEFT JOIN at_risk_base b ON b.month_start = m.month_start
LEFT JOIN monthly_churns mc ON mc.month_start = m.month_start
LEFT JOIN monthly_winbacks mw ON mw.month_start = m.month_start
LEFT JOIN monthly_revenue mr ON mr.month_start = m.month_start
ORDER BY m.month_start;


CREATE OR REPLACE VIEW vw_customer_360 AS
WITH latest_sub AS (
    SELECT DISTINCT ON (customer_id)
        customer_id,
        subscription_plan,
        payment_method,
        plan_price,
        auto_renew,
        subscription_expiry_date
    FROM subscriptions
    ORDER BY customer_id, transaction_date DESC, subscription_expiry_date DESC
),
sub_agg AS (
    SELECT
        customer_id,
        COUNT(*) AS total_transactions,
        ROUND(SUM(actual_amount_paid), 2) AS lifetime_cash_revenue_inr
    FROM subscriptions
    GROUP BY customer_id
),
act_agg AS (
    SELECT
        customer_id,
        COUNT(*) AS total_active_days,
        SUM(listening_minutes) AS total_listening_minutes,
        MAX(activity_date) AS last_activity_date
    FROM customer_activity
    GROUP BY customer_id
),
sup_agg AS (
    SELECT
        customer_id,
        COUNT(*) AS total_tickets,
        COUNT(*) FILTER (WHERE resolution_status <> 'Resolved') AS unresolved_tickets,
        ROUND(AVG(customer_satisfaction_score), 2) AS avg_csat_score
    FROM support_interactions
    GROUP BY customer_id
)
SELECT
    c.customer_id,
    c.registration_date,
    c.age,
    c.gender,
    c.city,
    c.subscription_source,
    c.customer_segment,
    cl.churn AS churn_at_extract,
    cl.churn_date,
    cl.churn_reason,
    ls.subscription_plan AS latest_plan,
    ls.payment_method AS latest_payment_method,
    ls.plan_price AS latest_plan_price_inr,
    ls.auto_renew AS latest_auto_renew,
    ls.subscription_expiry_date AS latest_expiry_date,
    COALESCE(sa.total_transactions, 0) AS total_transactions,
    COALESCE(sa.lifetime_cash_revenue_inr, 0.00) AS lifetime_cash_revenue_inr,
    COALESCE(aa.total_active_days, 0) AS total_active_days,
    COALESCE(aa.total_listening_minutes, 0) AS total_listening_minutes,
    aa.last_activity_date,
    COALESCE(sp.total_tickets, 0) AS total_tickets,
    COALESCE(sp.unresolved_tickets, 0) AS unresolved_tickets,
    sp.avg_csat_score
FROM customers c
JOIN churn_labels cl ON c.customer_id = cl.customer_id
LEFT JOIN latest_sub ls ON c.customer_id = ls.customer_id
LEFT JOIN sub_agg sa ON c.customer_id = sa.customer_id
LEFT JOIN act_agg aa ON c.customer_id = aa.customer_id
LEFT JOIN sup_agg sp ON c.customer_id = sp.customer_id;


CREATE OR REPLACE VIEW vw_plan_renewal_performance AS
SELECT
    s.subscription_plan,
    s.auto_renew,
    s.payment_method,
    COUNT(*) AS matured_expiries,
    COUNT(ce.customer_id) AS churned_expiries,
    ROUND(100.0 * COUNT(ce.customer_id) / NULLIF(COUNT(*), 0), 2) AS renewal_churn_rate_pct,
    ROUND(SUM(s.actual_amount_paid), 2) AS cash_revenue_inr
FROM subscriptions s
LEFT JOIN churn_events ce
  ON s.customer_id = ce.customer_id
 AND s.subscription_expiry_date = ce.expiry_date
WHERE s.subscription_expiry_date <= DATE '2026-05-30'
GROUP BY s.subscription_plan, s.auto_renew, s.payment_method;


CREATE OR REPLACE VIEW vw_cohort_retention AS
WITH customer_cohorts AS (
    SELECT
        customer_id,
        DATE_TRUNC('month', registration_date)::date AS cohort_month
    FROM customers
),
cohort_sizes AS (
    SELECT
        cohort_month,
        COUNT(*) AS cohort_size
    FROM customer_cohorts
    GROUP BY cohort_month
),
month_offsets AS (
    SELECT generate_series(0, 17) AS months_since_registration
),
cohort_grid AS (
    SELECT
        cs.cohort_month,
        cs.cohort_size,
        mo.months_since_registration,
        (cs.cohort_month + (mo.months_since_registration || ' months')::interval)::date AS period_start,
        ((cs.cohort_month + (mo.months_since_registration || ' months')::interval) + INTERVAL '1 month - 1 day')::date AS period_end
    FROM cohort_sizes cs
    CROSS JOIN month_offsets mo
    WHERE (cs.cohort_month + (mo.months_since_registration || ' months')::interval)::date <= DATE '2026-06-01'
),
active_in_month AS (
    SELECT DISTINCT
        cc.cohort_month,
        cg.months_since_registration,
        cc.customer_id
    FROM customer_cohorts cc
    JOIN cohort_grid cg
      ON cc.cohort_month = cg.cohort_month
    JOIN subscriptions s
      ON cc.customer_id = s.customer_id
     AND s.subscription_start_date <= cg.period_end
     AND s.subscription_expiry_date >= cg.period_start
)
SELECT
    cg.cohort_month,
    TO_CHAR(cg.cohort_month, 'YYYY-MM') AS cohort_year_month,
    cg.months_since_registration,
    cg.cohort_size,
    COUNT(aim.customer_id) AS retained_customers,
    ROUND(100.0 * COUNT(aim.customer_id) / NULLIF(cg.cohort_size, 0), 2) AS retention_rate_pct
FROM cohort_grid cg
LEFT JOIN active_in_month aim
  ON cg.cohort_month = aim.cohort_month
 AND cg.months_since_registration = aim.months_since_registration
GROUP BY cg.cohort_month, cg.months_since_registration, cg.cohort_size
ORDER BY cg.cohort_month, cg.months_since_registration;
