-- Churn analytics queries against the SQLite warehouse.
-- Run with:  sqlite3 data/warehouse/churn_warehouse.db < sql/churn_analytics.sql
-- NOTE: results reflect whatever was loaded -- the full Kaggle Telco file
-- or the labeled test fixture. Check data/reports/data_quality_report.json
-- ("data_source") before quoting any number.

-- 1. Overall churn / retention headline (actual Churn label)
SELECT
    COUNT(*)                               AS customers,
    SUM(churned)                           AS churned_customers,
    ROUND(100.0 * AVG(churned), 2)         AS churn_rate_pct,
    ROUND(100.0 - 100.0 * AVG(churned), 2) AS retention_rate_pct
FROM dim_customer;

-- 2. Actual churn rate by contract type
SELECT
    contract,
    COUNT(*)                       AS customers,
    SUM(churned)                   AS churned_customers,
    ROUND(100.0 * AVG(churned), 2) AS churn_rate_pct,
    ROUND(AVG(monthly_charges), 2) AS avg_monthly_charges
FROM dim_customer
GROUP BY contract
ORDER BY churn_rate_pct DESC;

-- 3. Actual churn rate by tenure band
SELECT
    tenure_band,
    COUNT(*)                       AS customers,
    ROUND(100.0 * AVG(churned), 2) AS churn_rate_pct
FROM customer_churn_features
GROUP BY tenure_band
ORDER BY MIN(tenure_months);

-- 4. Risk segments vs actual churn (does the heuristic separate churners?)
SELECT
    risk_segment,
    COUNT(*)                        AS customers,
    ROUND(AVG(churn_risk_score), 1) AS avg_risk_score,
    ROUND(100.0 * AVG(churned), 2)  AS actual_churn_rate_pct,
    ROUND(SUM(monthly_charges), 2)  AS monthly_revenue
FROM customer_churn_features
GROUP BY risk_segment
ORDER BY avg_risk_score DESC;

-- 5. Top 20 highest-risk customers who have not churned (retention list)
SELECT
    customer_id, contract, tenure_months, monthly_charges,
    churn_risk_score, top_churn_drivers
FROM customer_churn_features
WHERE churned = 0
ORDER BY churn_risk_score DESC
LIMIT 20;

-- 6. Churn drivers: churned vs retained averages
SELECT
    churned,
    COUNT(*)                        AS customers,
    ROUND(AVG(tenure_months), 1)    AS avg_tenure_months,
    ROUND(AVG(monthly_charges), 2)  AS avg_monthly_charges,
    ROUND(AVG(num_services), 2)     AS avg_num_services,
    ROUND(AVG(churn_risk_score), 1) AS avg_risk_score
FROM customer_churn_features
GROUP BY churned;

-- 7. Actual churn by internet service and payment method
SELECT
    internet_service,
    payment_method,
    COUNT(*)                       AS customers,
    ROUND(100.0 * AVG(churned), 2) AS churn_rate_pct
FROM dim_customer
GROUP BY internet_service, payment_method
ORDER BY churn_rate_pct DESC;

-- 8. KPI mart (dashboard-ready): actual churn/retention by contract x segment
SELECT *
FROM mart_churn_kpis
ORDER BY contract, churn_rate_pct DESC;
