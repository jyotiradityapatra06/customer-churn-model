# ChurnIQ: synthetic music-streaming churn dataset

**All data is synthetic.** It comes from a simulation of a fictional company and describes no real person or business.
Say so wherever you publish the project. Prices are in INR and are invented.

## Run
    pip install pandas numpy scikit-learn      # scikit-learn only for validate.py
    python generate_churniq.py                 # 15,000 customers, seed 42, into ./data
    python generate_churniq.py --customers 3000 --out data_small
    python generate_churniq.py --activity-scale 0.7 --support-scale 1.5
    python validate.py                         # integrity checks and signal report on ./data
Row counts scale roughly linearly with `--customers`. Same seed and library versions give the same data.

## Window
Registrations: 2025-01-15 to 2026-05-31. Extract date (last day of data): 2026-06-30.

## Churn definition
- A customer **churns** if no renewal transaction is made within **30 days after `subscription_expiry_date`**.
- `churn_date` = expiry + 31 days.
- `churn_labels.csv`: status on `observation_date` 2026-06-30. `churn=1` means churned and not returned.
  `churn=0` includes customers still in grace, whose outcome is not yet known.
- A churned customer may return (new transaction on or after `churn_date`). See `churn_events.csv`.

## Tables
| File | Grain | Notes |
|---|---|---|
| customers | customer | `age`, `gender`, `city` have deliberate blanks |
| subscriptions | paid period | adds `cancellation_date`. A renewal can be paid up to 5 days early or 30 days late |
| customer_activity | customer-day | **sampled** daily summaries, not every listening day. `last_active_date` = previous record's date (blank on first) |
| support_interactions | ticket | resolution hours only when Resolved; CSAT often blank. Status is the final status at extract |
| churn_labels | customer | status at extract date |
| churn_events (extra) | churn episode | use for monthly trends and win-backs |
| ml_snapshot_labels (extra) | customer with paid access on 2026-03-31 | `churn_next_90d`: churn_date in (2026-03-31, 2026-06-29] |

Activity inside the 30-day grace period is allowed (limited free listening). There is none while churned.

## Metric definitions
- **Overall churn rate (at extract):** mean of `churn_labels.churn`.
- **Monthly churn rate:** churn_events in month M / customers whose paid access had not lapsed beyond grace at the start of M.
  Do not plot raw churn counts as a trend: they rise because the customer base grows.
- **Tenure:** registration to churn_date, or to 2026-06-30 if not churned (right-censored; use Kaplan-Meier).
- **Revenue:** sum of `actual_amount_paid` (cash basis). For monthly recurring revenue, spread each payment over its period.
- **ARPC:** revenue / distinct paying customers in the period.
- **Revenue exposure:** sum over active customers of (predicted churn probability x monthly-equivalent plan price x months of horizon).
- **Cohorts:** registration month x months since registration with paid access.

## Modelling: avoid leakage
- Train on `ml_snapshot_labels`, with features built only from rows dated on or before 2026-03-31.
- Do not use `churn_reason`, `churn_date`, `cancellation_status` or `cancellation_date` as features.
  The last two are filled in around the churn decision.
- `resolution_status` is the status at extract, so for tickets near the snapshot it carries slight hindsight.
- Using `churn_labels` with all-time activity totals will leak the answer, because churned customers stop generating rows.

## Built-in behaviour
Churn odds at each expiry rise with declining engagement, recent unresolved or low-rated tickets, and manual renewal;
they fall with tenure and hidden loyalty. Acquisition source and plan length also matter, plus random noise.
These are designed effects: describe findings as recovering simulated patterns, not as market insight.

## Known limits
- Annual plans look very safe in the 90-day snapshot because few expire inside it, yet churn most **per renewal**. Compare plans per expiry.
- 2025 H1 monthly rates rest on a small base.
- No failed-payment rows, refunds, taxes, price changes or song-level events.
- `churn_reason` is simulated and only loosely tied to behaviour.
