"""Validation stage: data-quality checks that fail loudly.

Critical checks raise :class:`DataQualityError` so a bad load never
reaches the warehouse. Every check is also returned as a record for
the JSON data-quality report and the data_quality_checks table.
"""
from __future__ import annotations

import logging

import pandas as pd

logger = logging.getLogger(__name__)


class DataQualityError(RuntimeError):
    """Raised when a critical data-quality check fails."""


def _check(name: str, passed: bool, detail: str, critical: bool = True) -> dict:
    return {"check": name, "status": "pass" if passed else "fail",
            "critical": critical, "detail": detail}


def _raise_on_critical(checks: list[dict], stage: str) -> None:
    for check in checks:
        log = logger.info if check["status"] == "pass" else logger.error
        log("DQ check %-38s %s (%s)", check["check"],
            check["status"].upper(), check["detail"])
    failures = [c for c in checks if c["critical"] and c["status"] == "fail"]
    if failures:
        raise DataQualityError(
            f"{stage} data-quality checks failed: "
            + ", ".join(c["check"] for c in failures))


def validate_cleaned(df: pd.DataFrame) -> list[dict]:
    """Post-cleanse checks on the Telco customer table."""
    checks = [
        _check("customers_not_empty", len(df) > 0, f"{len(df)} customers"),
        _check("customer_id_unique", df["customer_id"].is_unique,
               f"{int(df['customer_id'].duplicated().sum())} duplicate IDs"),
        _check("customer_id_not_blank",
               bool((df["customer_id"].astype(str).str.strip() != "").all()),
               "blank customer IDs present" if
               (df["customer_id"].astype(str).str.strip() == "").any() else "none blank"),
        _check("churned_is_binary", set(df["churned"].unique()) <= {0, 1},
               f"values: {sorted(df['churned'].unique().tolist())}"),
        _check("tenure_non_negative", bool((df["tenure_months"] >= 0).all()),
               f"tenure range {df['tenure_months'].min()}-{df['tenure_months'].max()} months"),
        _check("monthly_charges_positive", bool((df["monthly_charges"] > 0).all()),
               f"monthly charges range {df['monthly_charges'].min():.2f}-"
               f"{df['monthly_charges'].max():.2f}"),
        _check("total_charges_non_negative_no_nulls",
               bool((df["total_charges"] >= 0).all() and df["total_charges"].notna().all()),
               f"{int(df['total_charges'].isna().sum())} nulls after imputation"),
        _check("contract_values_valid",
               set(df["contract"].unique()) <= {"Month-to-month", "One year", "Two year"},
               f"contracts: {sorted(df['contract'].unique().tolist())}"),
        _check("internet_service_values_valid",
               set(df["internet_service"].unique()) <= {"DSL", "Fiber optic", "No"},
               f"values: {sorted(df['internet_service'].unique().tolist())}"),
        _check("payment_method_values_valid",
               set(df["payment_method"].unique()) <= {
                   "Electronic check", "Mailed check",
                   "Bank transfer (automatic)", "Credit card (automatic)"},
               f"values: {sorted(df['payment_method'].unique().tolist())}"),
        _check("senior_citizen_binary", set(df["senior_citizen"].unique()) <= {0, 1},
               f"values: {sorted(df['senior_citizen'].unique().tolist())}"),
    ]
    # Non-critical: surface the known TotalCharges quirk rate.
    blank_rate = float(df["total_charges_was_blank"].mean()) if len(df) else 0.0
    checks.append(_check(
        "blank_total_charges_rate_below_5pct", blank_rate < 0.05,
        f"{blank_rate:.2%} of rows had blank TotalCharges (imputed)",
        critical=False))
    _raise_on_critical(checks, "Cleaned-data")
    return checks


def validate_features(features: pd.DataFrame) -> list[dict]:
    """Checks on the engineered feature table before load."""
    checks = [
        _check("features_one_row_per_customer", features["customer_id"].is_unique,
               f"{len(features)} feature rows"),
        _check("risk_score_in_range",
               bool(features["churn_risk_score"].between(0, 100).all()),
               f"score range {features['churn_risk_score'].min():.1f}-"
               f"{features['churn_risk_score'].max():.1f}"),
        _check("risk_segment_valid",
               set(features["risk_segment"].unique()) <= {"High", "Medium", "Low"},
               f"segments: {sorted(features['risk_segment'].unique().tolist())}"),
        _check("no_null_risk_score", features["churn_risk_score"].notna().all(),
               f"{int(features['churn_risk_score'].isna().sum())} null scores"),
        _check("tenure_band_valid",
               set(features["tenure_band"].unique())
               <= {"0-12 months", "13-24 months", "25-48 months", "49+ months"},
               f"bands: {sorted(features['tenure_band'].unique().tolist())}"),
    ]
    _raise_on_critical(checks, "Feature")
    return checks
