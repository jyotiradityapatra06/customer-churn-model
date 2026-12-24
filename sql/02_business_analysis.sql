-- ChurnIQ Phase 3: PostgreSQL 18 Business Analysis Queries
-- Metric definitions strictly follow docs/dataset_methodology.md
-- All data is synthetic (window: 2025-01-15 to 2026-06-30, currency: INR)

-- [QUERY: executive_kpi_summary]
WITH customer_base AS (
    SELECT
        COUNT(*) AS total_customers
    FROM customers
),
extract_churn AS (
    SELECT
        SUM(churn) AS extract_churned_customers,
        ROUND(100.0 * AVG(churn), 2) AS extract_churn_rate_pct
    FROM churn_labels
),
event_stats AS (
    SELECT
        COUNT(DISTINCT customer_id) AS ever_churned_customers,
        COUNT(*) AS total_churn_events,
        COUNT(*) FILTER (WHERE reactivation_date IS NOT NULL) AS winback_count,
        ROUND(
            100.0 * COUNT(*) FILTER (WHERE reactivation_date IS NOT NULL) / NULLIF(COUNT(*), 0),
            2
        ) AS winback_rate_pct
    FROM churn_events
),
revenue_stats AS (
    SELECT
        ROUND(SUM(actual_amount_paid), 2) AS total_cash_revenue_inr,
        COUNT(DISTINCT customer_id) AS paying_customers,
        ROUND(SUM(actual_amount_paid) / NULLIF(COUNT(DISTINCT customer_id), 0), 2) AS overall_arpc_inr
    FROM subscriptions
)
SELECT
    cb.total_customers,
    ec.extract_churned_customers,
    ec.extract_churn_rate_pct,
    es.ever_churned_customers,
    ROUND(100.0 * es.ever_churned_customers / NULLIF(cb.total_customers, 0), 2) AS ever_churned_rate_pct,
    es.total_churn_events,
    es.winback_count,
    es.winback_rate_pct,
    rs.total_cash_revenue_inr,
    rs.paying_customers,
    rs.overall_arpc_inr
FROM customer_base cb
CROSS JOIN extract_churn ec
CROSS JOIN event_stats es
CROSS JOIN revenue_stats rs;


-- [QUERY: monthly_churn_trend]
-- Monthly churn rate = churn_events in month M / customers whose paid access
-- had not lapsed beyond the 30-day grace window at the start of month M.
WITH months AS (
    SELECT gs::date AS month_start
    FROM generate_series('2025-03-01'::date, '2026-06-01'::date, '1 month'::interval) AS gs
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
        COUNT(*) AS churn_events_count
    FROM churn_events
    GROUP BY DATE_TRUNC('month', churn_date)::date
),
monthly_winbacks AS (
    SELECT
        DATE_TRUNC('month', reactivation_date)::date AS month_start,
        COUNT(*) AS winback_events_count
    FROM churn_events
    WHERE reactivation_date IS NOT NULL
    GROUP BY DATE_TRUNC('month', reactivation_date)::date
)
SELECT
    TO_CHAR(m.month_start, 'YYYY-MM') AS month,
    COALESCE(b.at_risk_customers, 0) AS at_risk_customers,
    COALESCE(mc.churn_events_count, 0) AS churn_events,
    ROUND(
        100.0 * COALESCE(mc.churn_events_count, 0) / NULLIF(b.at_risk_customers, 0),
        2
    ) AS monthly_churn_rate_pct,
    COALESCE(mw.winback_events_count, 0) AS winback_events
FROM months m
LEFT JOIN at_risk_base b ON b.month_start = m.month_start
LEFT JOIN monthly_churns mc ON mc.month_start = m.month_start
LEFT JOIN monthly_winbacks mw ON mw.month_start = m.month_start
ORDER BY m.month_start;


-- [QUERY: plan_renewal_churn]
-- Compare churn per matured subscription expiry (expiry_date <= 2026-05-30 so the
-- 30-day grace window finishes on or before the 2026-06-30 extract date).
SELECT
    s.subscription_plan,
    s.auto_renew,
    COUNT(*) AS matured_expiries,
    COUNT(ce.customer_id) AS churned_expiries,
    ROUND(100.0 * COUNT(ce.customer_id) / NULLIF(COUNT(*), 0), 2) AS renewal_churn_rate_pct,
    ROUND(AVG(s.plan_price), 2) AS avg_plan_price_inr
FROM subscriptions s
LEFT JOIN churn_events ce
  ON s.customer_id = ce.customer_id
 AND s.subscription_expiry_date = ce.expiry_date
WHERE s.subscription_expiry_date <= DATE '2026-05-30'
GROUP BY s.subscription_plan, s.auto_renew
ORDER BY renewal_churn_rate_pct DESC, s.subscription_plan, s.auto_renew;


-- [QUERY: support_friction_impact]
-- Segment customers by unresolved ticket count (0, 1, 2+) and evaluate extract churn & CSAT.
WITH customer_support AS (
    SELECT
        c.customer_id,
        COUNT(si.interaction_id) AS total_tickets,
        COUNT(si.interaction_id) FILTER (WHERE si.resolution_status <> 'Resolved') AS unresolved_tickets,
        AVG(si.customer_satisfaction_score) AS cust_avg_csat,
        AVG(si.resolution_time_hours) AS cust_avg_res_hours
    FROM customers c
    LEFT JOIN support_interactions si
      ON c.customer_id = si.customer_id
    GROUP BY c.customer_id
),
bucketed AS (
    SELECT
        cs.customer_id,
        CASE
            WHEN cs.unresolved_tickets = 0 THEN '0'
            WHEN cs.unresolved_tickets = 1 THEN '1'
            ELSE '2+'
        END AS unresolved_ticket_bucket,
        cs.cust_avg_csat,
        cs.cust_avg_res_hours,
        cl.churn
    FROM customer_support cs
    JOIN churn_labels cl
      ON cs.customer_id = cl.customer_id
)
SELECT
    unresolved_ticket_bucket,
    COUNT(*) AS customers_count,
    SUM(churn) AS churned_customers,
    ROUND(100.0 * AVG(churn), 2) AS extract_churn_rate_pct,
    ROUND(AVG(cust_avg_csat), 2) AS avg_csat_score,
    ROUND(AVG(cust_avg_res_hours), 2) AS avg_resolution_hours
FROM bucketed
GROUP BY unresolved_ticket_bucket
ORDER BY
    CASE unresolved_ticket_bucket
        WHEN '0' THEN 1
        WHEN '1' THEN 2
        ELSE 3
    END;


-- [QUERY: cohort_retention_matrix]
-- Registration month cohorts (YYYY-MM) tracked across months since registration with active paid access.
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
    TO_CHAR(cg.cohort_month, 'YYYY-MM') AS cohort_month,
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
