-- ChurnIQ Phase 4: Power BI ML Risk Overview View
-- Joins ML snapshot predictions with customer demographics and 360 metrics.

CREATE OR REPLACE VIEW vw_ml_risk_overview AS
SELECT
    p.customer_id,
    c.registration_date,
    c.age,
    c.gender,
    c.city,
    c.subscription_source,
    c.customer_segment,
    p.subscription_plan,
    p.auto_renew,
    p.monthly_equiv_price,
    p.predicted_churn_prob,
    p.risk_tier,
    p.revenue_exposure_90d_inr,
    p.churn_next_90d,
    p.data_split,
    v.lifetime_cash_revenue_inr,
    v.total_active_days,
    v.total_listening_minutes,
    v.unresolved_tickets,
    v.avg_csat_score
FROM ml_churn_predictions p
JOIN customers c
  ON p.customer_id = c.customer_id
LEFT JOIN vw_customer_360 v
  ON p.customer_id = v.customer_id;
