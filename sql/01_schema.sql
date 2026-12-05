-- ChurnIQ PostgreSQL 18 Schema
-- All data is synthetic (window: 2025-01-15 to 2026-06-30, currency: INR)

DROP TABLE IF EXISTS ml_snapshot_labels CASCADE;
DROP TABLE IF EXISTS churn_labels CASCADE;
DROP TABLE IF EXISTS churn_events CASCADE;
DROP TABLE IF EXISTS support_interactions CASCADE;
DROP TABLE IF EXISTS customer_activity CASCADE;
DROP TABLE IF EXISTS subscriptions CASCADE;
DROP TABLE IF EXISTS customers CASCADE;

CREATE TABLE customers (
    customer_id          VARCHAR(32) PRIMARY KEY,
    registration_date    DATE NOT NULL,
    age                  INTEGER CHECK (age IS NULL OR (age >= 13 AND age <= 100)),
    gender               VARCHAR(32) NOT NULL DEFAULT 'Unknown',
    city                 VARCHAR(64) NOT NULL DEFAULT 'Unknown',
    subscription_source  VARCHAR(64) NOT NULL,
    customer_segment     VARCHAR(64) NOT NULL
);

CREATE TABLE subscriptions (
    transaction_id            VARCHAR(32) PRIMARY KEY,
    customer_id               VARCHAR(32) NOT NULL REFERENCES customers(customer_id),
    subscription_plan         VARCHAR(64) NOT NULL,
    payment_method            VARCHAR(64) NOT NULL,
    transaction_date          DATE NOT NULL,
    plan_price                NUMERIC(10, 2) NOT NULL CHECK (plan_price >= 0),
    actual_amount_paid        NUMERIC(10, 2) NOT NULL CHECK (actual_amount_paid >= 0),
    subscription_start_date   DATE NOT NULL,
    subscription_expiry_date  DATE NOT NULL,
    auto_renew                BOOLEAN NOT NULL,
    cancellation_status       VARCHAR(32) NOT NULL,
    cancellation_date         DATE
);

CREATE TABLE customer_activity (
    activity_id          VARCHAR(32) PRIMARY KEY,
    customer_id          VARCHAR(32) NOT NULL REFERENCES customers(customer_id),
    activity_date        DATE NOT NULL,
    listening_minutes    INTEGER NOT NULL CHECK (listening_minutes >= 0),
    songs_played         INTEGER NOT NULL CHECK (songs_played >= 0),
    unique_songs_played  INTEGER NOT NULL CHECK (unique_songs_played >= 0 AND unique_songs_played <= songs_played),
    sessions_count       INTEGER NOT NULL CHECK (sessions_count >= 0),
    last_active_date     DATE
);

CREATE TABLE support_interactions (
    interaction_id               VARCHAR(32) PRIMARY KEY,
    customer_id                  VARCHAR(32) NOT NULL REFERENCES customers(customer_id),
    interaction_date             DATE NOT NULL,
    issue_category               VARCHAR(64) NOT NULL,
    resolution_status            VARCHAR(32) NOT NULL,
    resolution_time_hours        NUMERIC(8, 2) CHECK (resolution_time_hours IS NULL OR resolution_time_hours >= 0),
    customer_satisfaction_score  NUMERIC(3, 1) CHECK (customer_satisfaction_score IS NULL OR (customer_satisfaction_score >= 1 AND customer_satisfaction_score <= 5))
);

CREATE TABLE churn_events (
    customer_id        VARCHAR(32) NOT NULL REFERENCES customers(customer_id),
    expiry_date        DATE NOT NULL,
    churn_date         DATE NOT NULL,
    churn_reason       VARCHAR(64) NOT NULL,
    reactivation_date  DATE,
    PRIMARY KEY (customer_id, expiry_date)
);

CREATE TABLE churn_labels (
    customer_id       VARCHAR(32) PRIMARY KEY REFERENCES customers(customer_id),
    observation_date  DATE NOT NULL,
    churn             SMALLINT NOT NULL CHECK (churn IN (0, 1)),
    churn_date        DATE,
    churn_reason      VARCHAR(64)
);

CREATE TABLE ml_snapshot_labels (
    customer_id       VARCHAR(32) PRIMARY KEY REFERENCES customers(customer_id),
    snapshot_date     DATE NOT NULL,
    horizon_end_date  DATE NOT NULL,
    churn_next_90d    SMALLINT NOT NULL CHECK (churn_next_90d IN (0, 1))
);

-- Indexes for analytical queries and temporal joins
CREATE INDEX idx_customers_reg_date ON customers(registration_date);
CREATE INDEX idx_subs_customer_id ON subscriptions(customer_id);
CREATE INDEX idx_subs_expiry_date ON subscriptions(subscription_expiry_date);
CREATE INDEX idx_subs_txn_date ON subscriptions(transaction_date);
CREATE INDEX idx_activity_customer_date ON customer_activity(customer_id, activity_date);
CREATE INDEX idx_activity_date ON customer_activity(activity_date);
CREATE INDEX idx_support_customer_date ON support_interactions(customer_id, interaction_date);
CREATE INDEX idx_churn_events_churn_date ON churn_events(churn_date);
CREATE INDEX idx_churn_labels_churn ON churn_labels(churn);