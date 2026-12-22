-- Customer Churn Analytics warehouse schema (SQLite dialect).
-- Source: Kaggle Telco Customer Churn (blastchar/telco-customer-churn).
-- The loader drops and recreates these tables on every run, which is
-- what makes pipeline reruns idempotent.

DROP TABLE IF EXISTS mart_churn_kpis;
DROP TABLE IF EXISTS customer_churn_features;
DROP TABLE IF EXISTS dim_customer;
DROP TABLE IF EXISTS data_quality_checks;

-- Cleansed customer dimension (one row per customer).
CREATE TABLE dim_customer (
    customer_id             TEXT PRIMARY KEY,
    gender                  TEXT,
    senior_citizen          INTEGER CHECK (senior_citizen IN (0, 1)),
    partner                 TEXT,
    dependents              TEXT,
    tenure_months           INTEGER NOT NULL CHECK (tenure_months >= 0),
    phone_service           TEXT,
    multiple_lines          TEXT,
    internet_service        TEXT,
    online_security         TEXT,
    online_backup           TEXT,
    device_protection       TEXT,
    tech_support            TEXT,
    streaming_tv            TEXT,
    streaming_movies        TEXT,
    contract                TEXT,
    paperless_billing       TEXT,
    payment_method          TEXT,
    monthly_charges         REAL NOT NULL CHECK (monthly_charges > 0),
    total_charges           REAL NOT NULL CHECK (total_charges >= 0),
    total_charges_was_blank INTEGER NOT NULL,  -- 1 if source TotalCharges was blank
    churned                 INTEGER NOT NULL CHECK (churned IN (0, 1))
);
CREATE INDEX idx_customer_contract ON dim_customer (contract);
CREATE INDEX idx_customer_churned ON dim_customer (churned);

-- Analysis-ready feature table: dim columns + engineered features + risk score.
CREATE TABLE customer_churn_features (
    customer_id             TEXT PRIMARY KEY REFERENCES dim_customer (customer_id),
    gender                  TEXT,
    senior_citizen          INTEGER,
    partner                 TEXT,
    dependents              TEXT,
    tenure_months           INTEGER,
    phone_service           TEXT,
    multiple_lines          TEXT,
    internet_service        TEXT,
    online_security         TEXT,
    online_backup           TEXT,
    device_protection       TEXT,
    tech_support            TEXT,
    streaming_tv            TEXT,
    streaming_movies        TEXT,
    contract                TEXT,
    paperless_billing       TEXT,
    payment_method          TEXT,
    monthly_charges         REAL,
    total_charges           REAL,
    total_charges_was_blank INTEGER,
    churned                 INTEGER,
    tenure_band             TEXT,
    avg_monthly_charge      REAL,
    has_internet            INTEGER,
    has_phone               INTEGER,
    num_addon_services      INTEGER,
    num_services            INTEGER,
    is_month_to_month       INTEGER,
    is_electronic_check     INTEGER,
    is_fiber_optic          INTEGER,
    charges_per_service     REAL,
    risk_contract           REAL,
    risk_short_tenure       REAL,
    risk_monthly_charges    REAL,
    risk_payment_method     REAL,
    risk_no_protection      REAL,
    risk_few_services       REAL,
    risk_fiber_optic        REAL,
    risk_senior_paperless   REAL,
    churn_risk_score        REAL CHECK (churn_risk_score BETWEEN 0 AND 100),
    risk_segment            TEXT CHECK (risk_segment IN ('High', 'Medium', 'Low')),
    top_churn_drivers       TEXT
);
CREATE INDEX idx_features_segment ON customer_churn_features (risk_segment);
CREATE INDEX idx_features_score ON customer_churn_features (churn_risk_score DESC);

-- Retention KPI mart for dashboards (contract x risk segment).
-- churn_rate_pct is the ACTUAL churn rate from the Churn label.
CREATE TABLE mart_churn_kpis (
    contract              TEXT NOT NULL,
    risk_segment          TEXT NOT NULL,
    customers             INTEGER NOT NULL,
    churned_customers     INTEGER NOT NULL,
    churn_rate_pct        REAL,
    retention_rate_pct    REAL,
    avg_risk_score        REAL,
    avg_monthly_charges   REAL,
    total_monthly_revenue REAL,
    avg_tenure_months     REAL,
    PRIMARY KEY (contract, risk_segment)
);

-- Every data-quality check executed by the validation stage.
CREATE TABLE data_quality_checks (
    check_name TEXT NOT NULL,
    status     TEXT NOT NULL CHECK (status IN ('pass', 'fail')),
    critical   INTEGER NOT NULL,
    detail     TEXT
);
