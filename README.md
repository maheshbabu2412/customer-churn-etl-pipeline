# End-to-End ETL Pipeline for Customer Churn Analytics

A runnable data-engineering portfolio project by **Mahesh Babu Pallapolu**:
an ETL pipeline in Python and SQL that extracts customer subscription,
billing and service data, cleanses and validates it, engineers churn
features, scores churn risk, and loads analysis-ready tables into a
SQLite warehouse with Power BI-ready exports for churn-pattern,
segmentation and retention-KPI reporting.

**Primary dataset:** Kaggle **Telco Customer Churn** (see below).
The pipeline also runs end-to-end on a clearly labeled, schema-identical
**test fixture** when Kaggle credentials are not available — fixture
numbers are never presented as Kaggle results.

## Architecture

```mermaid
flowchart LR
    A["Kaggle: blastchar/telco-customer-churn<br/>WA_Fn-UseC_-Telco-Customer-Churn.csv"] -->|src/download_data.py<br/>your Kaggle credentials| B[data/raw/]
    F["Test fixture<br/>src/generate_data.py<br/>(schema-identical, fabricated)"] -.->|fallback only| B
    B --> C[Extract<br/>src/extract.py]
    C --> D[Transform / cleanse<br/>src/transform.py]
    D --> E[Validate<br/>src/validate.py<br/>fails loudly]
    E --> G[Feature engineering +<br/>risk score<br/>src/features.py]
    G --> H[(SQLite warehouse<br/>sql/schema.sql)]
    G --> I[Power BI CSV exports<br/>data/processed/powerbi/]
    E --> J[data_quality_report.json]
    H --> K[SQL analytics<br/>sql/churn_analytics.sql]
    I --> L[Power BI dashboard<br/>docs/powerbi_guide.md]
```

## Tech stack

- **Python 3.12** (stdlib + `pandas` / `numpy` only)
- **SQL / SQLite** (`sqlite3`) for the warehouse and analytics queries
- **Power BI-ready CSV exports** + DAX/dashboard build guide (no `.pbix`)
- `unittest` test suite; optional `kaggle` / `kagglehub` for download

## Dataset: Kaggle Telco Customer Churn

- **Page:** https://www.kaggle.com/datasets/blastchar/telco-customer-churn
- **Slug:** `blastchar/telco-customer-churn`
- **File:** `WA_Fn-UseC_-Telco-Customer-Churn.csv` — 7,043 rows × 21 columns
- **Origin / license:** IBM sample telco data, published on Kaggle by
  blastchar. Data files © Original Authors. This repo does **not**
  redistribute the dataset: `data/` is gitignored and you download it
  with your own Kaggle account.

### Download it

One-time credential setup:

1. Create a Kaggle account; open the dataset page and accept its terms.
2. Kaggle → **Settings → API → Create New Token** (downloads `kaggle.json`).
3. Save it as `~/.kaggle/kaggle.json`, then `chmod 600 ~/.kaggle/kaggle.json`
   (or set `KAGGLE_USERNAME` / `KAGGLE_KEY` environment variables).
   Never paste the token into chat, code, or the repo.
4. `pip install kaggle` (or `pip install kagglehub`).

Then either:

```bash
python -m src.download_data
# equivalent Kaggle CLI:
kaggle datasets download -d blastchar/telco-customer-churn -p data/raw --unzip
```

### Schema (21 columns)

| Column | Meaning |
|---|---|
| `customerID` | Customer identifier |
| `gender`, `SeniorCitizen`, `Partner`, `Dependents` | Demographics |
| `tenure` | Months with the company |
| `PhoneService`, `MultipleLines` | Phone services (`No phone service` possible) |
| `InternetService` | DSL / Fiber optic / No |
| `OnlineSecurity`, `OnlineBackup`, `DeviceProtection`, `TechSupport`, `StreamingTV`, `StreamingMovies` | Internet add-ons (`No internet service` possible) |
| `Contract` | Month-to-month / One year / Two year |
| `PaperlessBilling`, `PaymentMethod` | Billing profile |
| `MonthlyCharges`, `TotalCharges` | Charges; **TotalCharges has blank strings for some tenure=0 customers** |
| `Churn` | Yes/No label — actual churn outcome |

## Quickstart

```bash
pip install -r requirements.txt

# Real data (after the Kaggle setup above):
python -m src.download_data
python run_pipeline.py --source kaggle

# Or, without Kaggle credentials, the labeled test fixture:
python run_pipeline.py --source fixture

# Default (--source auto): Kaggle file if present in data/raw/, else fixture
python run_pipeline.py
python -m src.pipeline --help     # all options (also CHURN_* env vars)
```

Outputs (all gitignored, regenerated each run):

- `data/warehouse/churn_warehouse.db` — SQLite warehouse
- `data/processed/powerbi/*.csv` — dashboard-ready tables
- `data/reports/data_quality_report.json` — cleansing counts, every
  validation check, row counts, and the `data_source` label

Run the analytics queries and tests:

```bash
sqlite3 data/warehouse/churn_warehouse.db < sql/churn_analytics.sql
python -m unittest discover -s tests -v
```

## Pipeline stages

1. **Extract** (`src/extract.py`) — reads the CSV as raw strings,
   verifies the exact 21-column Telco schema.
2. **Transform** (`src/transform.py`) — snake_case columns, typed
   numerics, deduplication on `customerID`, whitespace/casing fixes,
   blank-`TotalCharges` handling (flagged in `total_charges_was_blank`;
   imputed as 0 at tenure 0, else `MonthlyCharges × tenure`), invalid
   rows dropped and counted. `No internet/phone service` values are
   preserved as explicit categories.
3. **Validate** (`src/validate.py`) — critical checks (unique IDs,
   binary churn label, non-negative tenure/charges, valid contract /
   internet / payment values, …) **raise and stop the load** on failure.
4. **Features** (`src/features.py`) — tenure bands, average monthly
   charge, service counts (`num_services`, add-ons), contract/payment/
   fiber risk flags, charges per service, and a transparent rule-based
   **churn risk score (0–100)** with per-signal components and
   `top_churn_drivers` text. Segments: High ≥ 60, Medium ≥ 40, else Low.
   The score is an auditable heuristic, not a trained ML model.
5. **Load** (`src/load.py`) — recreates the warehouse from
   `sql/schema.sql` (idempotent reruns: identical row counts), writes
   Power BI CSVs and the JSON data-quality report.

### Warehouse model

| Table | Grain / purpose |
|---|---|
| `dim_customer` | Cleansed customer dimension, 1 row per customer |
| `customer_churn_features` | Analysis-ready features + risk score/segment |
| `mart_churn_kpis` | Contract × risk-segment KPIs; churn/retention rates computed from the **actual `Churn` label** |
| `data_quality_checks` | Every validation check executed, pass/fail |

## Sample output — test fixture run (NOT Kaggle results)

The numbers below come from the 600-row fabricated test fixture
(`--source fixture`, seed 42) and exist only to show the output shape.
Run with `--source kaggle` for real Telco numbers.

```text
Cleansed: 606 raw rows -> 600 clean (6 duplicate IDs removed,
19 blank TotalCharges imputed); 17/17 data-quality checks passed.
Customers: 600 | churned: 231 | actual churn rate: 38.50% (fixture)
Risk segments: High 192 | Medium 255 | Low 153
```

Actual churn rate by segment (fixture — shows the heuristic separating
churners even on fabricated data):

| risk_segment | customers | avg risk score | actual churn rate |
|---|---|---|---|
| High | 192 | 69.3 | 60.94% |
| Medium | 255 | 50.6 | 34.51% |
| Low | 153 | 29.7 | 16.99% |

Actual churn rate by contract (fixture):

| contract | customers | churn rate |
|---|---|---|
| Month-to-month | 329 | 49.85% |
| One year | 117 | 28.21% |
| Two year | 154 | 22.08% |

## Validation rules (critical unless noted)

Unique non-blank `customer_id` · churn label binary · tenure ≥ 0 ·
monthly charges > 0 · total charges ≥ 0 with no nulls after imputation ·
contract ∈ {Month-to-month, One year, Two year} · internet service ∈
{DSL, Fiber optic, No} · payment method in the four known values ·
senior-citizen binary · one feature row per customer · risk score in
[0, 100] · valid segment/tenure band. Non-critical warning: blank
`TotalCharges` rate above 5%.

## Repository structure

```text
.
├── run_pipeline.py            # convenience entry point
├── requirements.txt
├── docs/powerbi_guide.md      # DAX measures + dashboard layout
├── sql/
│   ├── schema.sql             # warehouse DDL
│   └── churn_analytics.sql    # 8 analytics queries
├── src/
│   ├── config.py              # CLI args + CHURN_* env vars
│   ├── download_data.py       # Kaggle download (your credentials)
│   ├── generate_data.py       # schema-identical TEST FIXTURE generator
│   ├── extract.py             # schema-verified CSV extract
│   ├── transform.py           # cleansing + fix counts
│   ├── validate.py            # fail-loud data-quality checks
│   ├── features.py            # features, risk score, KPI mart
│   ├── load.py                # SQLite load + Power BI exports
│   └── pipeline.py            # orchestration (python -m src.pipeline)
└── tests/                     # unittest: transform/validate/features/pipeline
```

## Honest limitations

- The risk score is a documented heuristic, not a trained/validated ML
  model; segment quality should be judged against the actual churn
  rates in `mart_churn_kpis` on the real dataset.
- No `.pbix` is shipped — `docs/powerbi_guide.md` rebuilds the
  dashboard from the exported CSVs.
- SQLite is a local warehouse stand-in; the SQL model ports directly to
  Snowflake/PostgreSQL-style warehouses, but no cloud deployment is
  included.
- The test fixture is fabricated and deliberately churn-heavy; never
  quote fixture numbers as Telco/Kaggle findings. The data-quality
  report's `data_source` field always states which source was loaded.
- Blank `TotalCharges` imputation (`MonthlyCharges × tenure`) is an
  estimate, flagged per row in `total_charges_was_blank`.

## License

Code: MIT (see `LICENSE`). Dataset: © Original Authors via Kaggle —
download it yourself; do not redistribute.
