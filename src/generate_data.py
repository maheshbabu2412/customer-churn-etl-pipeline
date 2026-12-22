"""Schema-identical TEST FIXTURE generator for the Telco Customer Churn data.

The real dataset is Kaggle "Telco Customer Churn" by blastchar
(blastchar/telco-customer-churn) and is downloaded with the user's own
Kaggle credentials via src/download_data.py -- it is never committed to
this repo. This fixture exists only so the pipeline and tests can run
in environments without Kaggle credentials (CI, a fresh clone).

It reproduces the exact 21-column schema and the dataset's known quirks:
  * TotalCharges is a blank string for some tenure=0 customers
  * "No internet service" / "No phone service" categorical values
plus a few injected defects (duplicate customerIDs, stray whitespace,
inconsistent Yes/No casing) so cleansing is exercised.

Fixture rows are fabricated. Numbers computed from the fixture are NOT
Kaggle dataset results and must never be presented as such.
"""
from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

INTERNET_ADDONS = ["OnlineSecurity", "OnlineBackup", "DeviceProtection",
                   "TechSupport", "StreamingTV", "StreamingMovies"]


def generate_fixture(n_rows: int = 600, seed: int = 42) -> pd.DataFrame:
    """Return a deterministic, schema-identical Telco test fixture."""
    rng = np.random.default_rng(seed)
    n = n_rows

    tenure = rng.choice([0, 1, 2, 3, 6, 12, 18, 24, 36, 48, 60, 72], size=n,
                        p=[.04, .06, .05, .07, .12, .14, .12, .12, .10, .08, .06, .04])
    contract = rng.choice(["Month-to-month", "One year", "Two year"], size=n,
                          p=[0.55, 0.21, 0.24])
    internet = rng.choice(["DSL", "Fiber optic", "No"], size=n, p=[0.34, 0.44, 0.22])
    phone = rng.choice(["Yes", "No"], size=n, p=[0.90, 0.10])
    payment = rng.choice(
        ["Electronic check", "Mailed check",
         "Bank transfer (automatic)", "Credit card (automatic)"],
        size=n, p=[0.34, 0.23, 0.22, 0.21])
    monthly = np.round(
        np.where(internet == "Fiber optic", rng.normal(85, 15, n),
                 np.where(internet == "DSL", rng.normal(55, 15, n),
                          rng.normal(22, 5, n))).clip(18, 120), 2)
    total = np.round(monthly * np.maximum(tenure, 0) * rng.uniform(0.95, 1.05, n), 2)

    # Synthetic churn pattern mirroring well-known Telco relationships
    # (month-to-month, fiber, electronic check, short tenure churn more).
    # This is a fixture-generation convenience, not a finding about real data.
    logit = (-1.6
             + 1.5 * (contract == "Month-to-month")
             + 0.6 * (internet == "Fiber optic")
             + 0.7 * (payment == "Electronic check")
             - 0.035 * tenure
             + 0.008 * monthly)
    churn_prob = 1 / (1 + np.exp(-logit))
    churn = np.where(rng.random(n) < churn_prob, "Yes", "No")

    def yes_no(p_yes: float) -> np.ndarray:
        return rng.choice(["Yes", "No"], size=n, p=[p_yes, 1 - p_yes])

    frame = pd.DataFrame({
        "customerID": [f"{1000 + i:04d}-FIXTURE" for i in range(n)],
        "gender": rng.choice(["Female", "Male"], size=n),
        "SeniorCitizen": rng.choice([0, 1], size=n, p=[0.84, 0.16]),
        "Partner": yes_no(0.48),
        "Dependents": yes_no(0.30),
        "tenure": tenure,
        "PhoneService": phone,
        "MultipleLines": np.where(phone == "No", "No phone service", yes_no(0.42)),
        "InternetService": internet,
        "Contract": contract,
        "PaperlessBilling": yes_no(0.59),
        "PaymentMethod": payment,
        "MonthlyCharges": monthly,
        "TotalCharges": ["" if t == 0 else f"{v:.2f}" for t, v in zip(tenure, total)],
        "Churn": churn,
    })
    for addon in INTERNET_ADDONS:
        frame[addon] = np.where(internet == "No", "No internet service", yes_no(0.40))
    frame = frame[[
        "customerID", "gender", "SeniorCitizen", "Partner", "Dependents",
        "tenure", "PhoneService", "MultipleLines", "InternetService",
        "OnlineSecurity", "OnlineBackup", "DeviceProtection", "TechSupport",
        "StreamingTV", "StreamingMovies", "Contract", "PaperlessBilling",
        "PaymentMethod", "MonthlyCharges", "TotalCharges", "Churn",
    ]]

    # Injected defects (fixture only): casing/whitespace noise + duplicates.
    idx = rng.choice(n, size=max(1, n // 50), replace=False)
    frame.loc[idx, "Partner"] = frame.loc[idx, "Partner"].str.lower()
    idx = rng.choice(n, size=max(1, n // 50), replace=False)
    frame.loc[idx, "Contract"] = " " + frame.loc[idx, "Contract"].astype(str) + " "
    dupes = frame.sample(frac=0.01, random_state=seed)
    frame = pd.concat([frame, dupes], ignore_index=True).sample(
        frac=1.0, random_state=seed).reset_index(drop=True)
    return frame


def write_fixture(fixture_path: Path, n_rows: int = 600, seed: int = 42) -> Path:
    """Generate the test fixture and write it to ``fixture_path``."""
    fixture_path.parent.mkdir(parents=True, exist_ok=True)
    frame = generate_fixture(n_rows=n_rows, seed=seed)
    frame.to_csv(fixture_path, index=False)
    logger.warning(
        "Wrote TEST FIXTURE (%d rows, fabricated, schema-identical to the "
        "Kaggle Telco dataset) -> %s. Fixture numbers are not Kaggle results.",
        len(frame), fixture_path)
    return fixture_path
