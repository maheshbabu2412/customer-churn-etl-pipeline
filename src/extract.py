"""Extract stage: read the Telco Customer Churn CSV and verify its schema.

Primary source: Kaggle "Telco Customer Churn" by blastchar
(blastchar/telco-customer-churn), file WA_Fn-UseC_-Telco-Customer-Churn.csv.
All values are read as strings so the transform stage owns type parsing
and can report quirks such as blank-string TotalCharges values.
"""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

EXPECTED_COLUMNS = [
    "customerID", "gender", "SeniorCitizen", "Partner", "Dependents",
    "tenure", "PhoneService", "MultipleLines", "InternetService",
    "OnlineSecurity", "OnlineBackup", "DeviceProtection", "TechSupport",
    "StreamingTV", "StreamingMovies", "Contract", "PaperlessBilling",
    "PaymentMethod", "MonthlyCharges", "TotalCharges", "Churn",
]


class ExtractError(RuntimeError):
    """Raised when the source file is missing or malformed."""


def extract(csv_path: Path) -> pd.DataFrame:
    """Load the Telco CSV as raw strings and verify the 21-column schema."""
    if not csv_path.exists():
        raise ExtractError(
            f"Source file not found: {csv_path}. Download it with "
            "`python -m src.download_data` (needs your Kaggle credentials), "
            "place WA_Fn-UseC_-Telco-Customer-Churn.csv there manually, "
            "or run the pipeline with --source fixture."
        )
    frame = pd.read_csv(csv_path, dtype=str, keep_default_na=False)
    missing = [c for c in EXPECTED_COLUMNS if c not in frame.columns]
    if missing:
        raise ExtractError(f"{csv_path.name} is missing columns: {missing}")
    extra = [c for c in frame.columns if c not in EXPECTED_COLUMNS]
    if extra:
        logger.warning("Ignoring unexpected columns: %s", extra)
        frame = frame[EXPECTED_COLUMNS]
    logger.info("Extracted %d rows x %d columns from %s",
                len(frame), len(frame.columns), csv_path.name)
    return frame
