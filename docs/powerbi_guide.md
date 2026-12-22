# Power BI dashboard guide

This repo ships **Power BI-ready CSV exports plus this build guide**
instead of a `.pbix` file, so the dashboard can be rebuilt in any
Power BI tenant and the underlying tables stay reviewable in Git.

> Data note: exports under `data/processed/powerbi/` reflect whatever
> the pipeline loaded — the full Kaggle Telco file or the labeled test
> fixture. Check `data/reports/data_quality_report.json`
> (`data_source`) before sharing any number from the dashboard.

## 1. Generate the exports

```bash
python -m src.download_data     # real Kaggle data (your credentials)
python run_pipeline.py --source kaggle
# exports land in data/processed/powerbi/
```

## 2. Import and model

In Power BI Desktop: **Get Data → Text/CSV** for each file:

| Table | Grain | Use |
|---|---|---|
| `dim_customer.csv` | 1 row / customer | slicers, demographics |
| `customer_churn_features.csv` | 1 row / customer | main fact/analysis table |
| `mart_churn_kpis.csv` | contract × risk segment | KPI cards, pre-aggregated |

Relationships: `dim_customer[customer_id]` 1→1
`customer_churn_features[customer_id]` (or simply use the features
table alone — it already carries the customer attributes).
Set `monthly_charges`, `total_charges` to Decimal, `churned` and
`senior_citizen` to Whole Number, and hide the `risk_*` component
columns from report view (keep them for drill-through explanations).

## 3. DAX measures

```dax
Customers = COUNTROWS ( customer_churn_features )

Churned Customers = SUM ( customer_churn_features[churned] )

Churn Rate % =
DIVIDE ( [Churned Customers], [Customers] ) * 100

Retention Rate % = 100 - [Churn Rate %]

Monthly Revenue = SUM ( customer_churn_features[monthly_charges] )

Revenue at Risk (High segment, not churned) =
CALCULATE (
    [Monthly Revenue],
    customer_churn_features[risk_segment] = "High",
    customer_churn_features[churned] = 0
)

Avg Risk Score = AVERAGE ( customer_churn_features[churn_risk_score] )

High-Risk Active Customers =
CALCULATE (
    [Customers],
    customer_churn_features[risk_segment] = "High",
    customer_churn_features[churned] = 0
)
```

Format `Churn Rate %` / `Retention Rate %` to 1 decimal, currency
measures as `$#,##0`.

## 4. Suggested dashboard layout (one page)

- **Top KPI cards:** Customers · Churn Rate % · Retention Rate % ·
  Monthly Revenue · Revenue at Risk · High-Risk Active Customers
- **Bar chart:** Churn Rate % by `contract` (expect month-to-month
  highest on the real dataset — verify after loading it)
- **Bar chart:** Churn Rate % by `tenure_band`, sorted
  0-12 → 49+ months (add a sort column if Power BI sorts alphabetically)
- **Column chart:** Customers and actual Churn Rate % by
  `risk_segment` (High / Medium / Low) — shows whether the risk
  heuristic separates actual churners
- **Matrix:** `mart_churn_kpis` — contract × risk segment with
  churn_rate_pct and retention_rate_pct (conditional formatting)
- **Table (retention call list):** filter `churned = 0`, sort by
  `churn_risk_score` descending; columns `customer_id`, `contract`,
  `tenure_months`, `monthly_charges`, `churn_risk_score`,
  `top_churn_drivers`
- **Slicers:** `contract`, `internet_service`, `payment_method`,
  `risk_segment`, `senior_citizen`

## 5. Refresh

Re-run the pipeline, then **Home → Refresh** in Power BI. The CSV
schemas are stable across runs, so visuals keep working.
