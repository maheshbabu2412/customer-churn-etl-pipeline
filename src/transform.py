"""Transform stage: cleanse the Telco Customer Churn extract.

Handles the dataset's known quirks and counts every fix for the
data-quality report:
  * TotalCharges blank strings (tenure=0 customers) -> numeric, flagged,
    and imputed (0 at tenure 0, else MonthlyCharges x tenure)
  * "No internet service" / "No phone service" kept as explicit values
  * duplicate customerIDs, stray whitespace, inconsistent casing
Output columns are snake_case and properly typed.
"""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

RENAME = {
    "customerID": "customer_id", "gender": "gender",
    "SeniorCitizen": "senior_citizen", "Partner": "partner",
    "Dependents": "dependents", "tenure": "tenure_months",
    "PhoneService": "phone_service", "MultipleLines": "multiple_lines",
    "InternetService": "internet_service", "OnlineSecurity": "online_security",
    "OnlineBackup": "online_backup", "DeviceProtection": "device_protection",
    "TechSupport": "tech_support", "StreamingTV": "streaming_tv",
    "StreamingMovies": "streaming_movies", "Contract": "contract",
    "PaperlessBilling": "paperless_billing", "PaymentMethod": "payment_method",
    "MonthlyCharges": "monthly_charges", "TotalCharges": "total_charges",
    "Churn": "churn",
}

YES_NO_COLUMNS = ["partner", "dependents", "phone_service", "paperless_billing"]
SERVICE_COLUMNS = ["multiple_lines", "online_security", "online_backup",
                   "device_protection", "tech_support", "streaming_tv",
                   "streaming_movies"]


def _title_yes_no(series: pd.Series) -> pd.Series:
    """Normalize yes/no-style values, preserving 'No internet/phone service'."""
    lowered = series.str.strip().str.lower()
    mapping = {"yes": "Yes", "no": "No",
               "no internet service": "No internet service",
               "no phone service": "No phone service"}
    return lowered.map(mapping).fillna(series.str.strip())


def clean_telco(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Cleanse the raw Telco frame; returns (clean frame, fix counts)."""
    stats: dict[str, int] = {"raw_rows": len(raw)}
    df = raw.rename(columns=RENAME).copy()
    for col in df.columns:
        df[col] = df[col].astype(str).str.strip()

    stats["missing_customer_id_dropped"] = int((df["customer_id"] == "").sum())
    df = df[df["customer_id"] != ""]
    stats["duplicate_customer_id_removed"] = int(df.duplicated("customer_id").sum())
    df = df.drop_duplicates(subset="customer_id", keep="first")

    # Numeric parsing (errors become NaN and are handled explicitly below).
    df["tenure_months"] = pd.to_numeric(df["tenure_months"], errors="coerce")
    df["monthly_charges"] = pd.to_numeric(df["monthly_charges"], errors="coerce")
    total_raw = df["total_charges"].replace("", np.nan)
    stats["blank_total_charges"] = int(total_raw.isna().sum())
    df["total_charges"] = pd.to_numeric(total_raw, errors="coerce")
    df["total_charges_was_blank"] = df["total_charges"].isna().astype(int)

    bad_numeric = df["tenure_months"].isna() | df["monthly_charges"].isna()
    stats["invalid_tenure_or_monthly_charges_dropped"] = int(bad_numeric.sum())
    df = df[~bad_numeric]
    negative = (df["tenure_months"] < 0) | (df["monthly_charges"] <= 0)
    stats["negative_tenure_or_charges_dropped"] = int(negative.sum())
    df = df[~negative]

    # Impute blank TotalCharges: 0 for brand-new (tenure=0) customers,
    # otherwise MonthlyCharges x tenure as a documented estimate.
    imputed = np.where(df["tenure_months"] == 0, 0.0,
                       df["monthly_charges"] * df["tenure_months"])
    df["total_charges"] = df["total_charges"].fillna(pd.Series(imputed, index=df.index))
    stats["blank_total_charges_imputed"] = int(df["total_charges_was_blank"].sum())

    df["tenure_months"] = df["tenure_months"].astype(int)
    df["senior_citizen"] = (pd.to_numeric(df["senior_citizen"], errors="coerce")
                            .fillna(0).clip(0, 1).astype(int))
    df["gender"] = df["gender"].str.title()
    for col in YES_NO_COLUMNS + SERVICE_COLUMNS:
        df[col] = _title_yes_no(df[col])
    df["internet_service"] = df["internet_service"].replace(
        {"Dsl": "DSL", "Fiber Optic": "Fiber optic", "No": "No"})
    df["internet_service"] = df["internet_service"].str.strip()
    df["contract"] = df["contract"].str.strip()
    df["payment_method"] = df["payment_method"].str.strip()

    churn_normalized = df["churn"].str.strip().str.lower()
    stats["invalid_churn_label_dropped"] = int(
        (~churn_normalized.isin(["yes", "no"])).sum())
    df = df[churn_normalized.isin(["yes", "no"])]
    df["churned"] = (df["churn"].str.strip().str.lower() == "yes").astype(int)
    df = df.drop(columns=["churn"])

    stats["clean_rows"] = len(df)
    logger.info("Cleansed Telco data: %s", stats)
    return df.reset_index(drop=True), stats


def transform(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Pipeline-facing wrapper around clean_telco."""
    return clean_telco(raw)
