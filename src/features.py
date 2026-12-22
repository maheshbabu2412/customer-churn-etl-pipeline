"""Feature engineering on the Telco Customer Churn columns.

Builds tenure bands, charge features, service-count and contract /
payment risk flags, plus a transparent rule-based churn risk score.
The score is an auditable heuristic for segmentation -- not a trained
ML model. Actual churn rates by segment are computed from the real
``Churn`` label in the KPI mart, so the heuristic can be judged
against observed outcomes in whatever data was loaded.
"""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

ADDON_COLUMNS = ["online_security", "online_backup", "device_protection",
                 "tech_support", "streaming_tv", "streaming_movies"]

# Risk-score weights (points out of 100). Documented, tunable, auditable.
WEIGHTS = {
    "contract": 25,        # month-to-month >> one year >> two year
    "short_tenure": 20,    # new customers churn most
    "monthly_charges": 15, # higher bill, higher churn propensity
    "payment_method": 10,  # electronic check is the riskiest in this dataset
    "no_protection": 10,   # no online security and/or no tech support
    "few_services": 10,    # lightly bundled customers leave more easily
    "fiber_optic": 5,      # fiber customers churn more in this dataset
    "senior_paperless": 5, # senior citizen + paperless billing
}


def tenure_band(months: pd.Series) -> pd.Series:
    return pd.cut(
        months, bins=[-1, 12, 24, 48, np.inf],
        labels=["0-12 months", "13-24 months", "25-48 months", "49+ months"],
    ).astype(str)


def _risk_components(df: pd.DataFrame) -> pd.DataFrame:
    comp = pd.DataFrame(index=df.index)
    comp["risk_contract"] = df["contract"].map(
        {"Month-to-month": WEIGHTS["contract"], "One year": 8.0,
         "Two year": 0.0}).fillna(WEIGHTS["contract"] / 2)
    comp["risk_short_tenure"] = WEIGHTS["short_tenure"] * np.clip(
        1 - df["tenure_months"] / 48, 0, 1)
    comp["risk_monthly_charges"] = WEIGHTS["monthly_charges"] * np.clip(
        (df["monthly_charges"] - 20) / 100, 0, 1)
    comp["risk_payment_method"] = df["payment_method"].map(
        {"Electronic check": WEIGHTS["payment_method"], "Mailed check": 5.0,
         "Bank transfer (automatic)": 0.0,
         "Credit card (automatic)": 0.0}).fillna(5.0)
    comp["risk_no_protection"] = (
        5.0 * (df["online_security"] == "No")
        + 5.0 * (df["tech_support"] == "No"))
    comp["risk_few_services"] = WEIGHTS["few_services"] * np.clip(
        1 - df["num_services"] / 8, 0, 1)
    comp["risk_fiber_optic"] = WEIGHTS["fiber_optic"] * (
        df["internet_service"] == "Fiber optic")
    comp["risk_senior_paperless"] = (
        2.5 * df["senior_citizen"]
        + 2.5 * (df["paperless_billing"] == "Yes"))
    return comp.round(2)


_DRIVER_LABELS = {
    "risk_contract": "month-to-month contract",
    "risk_short_tenure": "short tenure",
    "risk_monthly_charges": "high monthly charges",
    "risk_payment_method": "electronic-check payment",
    "risk_no_protection": "no online security / tech support",
    "risk_few_services": "few bundled services",
    "risk_fiber_optic": "fiber-optic plan",
    "risk_senior_paperless": "senior / paperless billing",
}


def _top_drivers(row: pd.Series, top_n: int = 2) -> str:
    ranked = sorted(_DRIVER_LABELS, key=lambda c: row[c], reverse=True)
    drivers = [_DRIVER_LABELS[c] for c in ranked[:top_n] if row[c] >= 4]
    return "; ".join(drivers) if drivers else "no strong churn signals"


def build_features(cleaned: pd.DataFrame) -> pd.DataFrame:
    """Engineer the per-customer churn feature table."""
    df = cleaned.copy()
    df["tenure_band"] = tenure_band(df["tenure_months"])
    df["avg_monthly_charge"] = np.where(
        df["tenure_months"] > 0,
        df["total_charges"] / df["tenure_months"],
        df["monthly_charges"]).round(2)
    df["has_internet"] = (df["internet_service"] != "No").astype(int)
    df["has_phone"] = (df["phone_service"] == "Yes").astype(int)
    df["num_addon_services"] = sum(
        (df[col] == "Yes").astype(int) for col in ADDON_COLUMNS)
    df["num_services"] = (df["has_phone"] + (df["multiple_lines"] == "Yes").astype(int)
                          + df["has_internet"] + df["num_addon_services"])
    df["is_month_to_month"] = (df["contract"] == "Month-to-month").astype(int)
    df["is_electronic_check"] = (df["payment_method"] == "Electronic check").astype(int)
    df["is_fiber_optic"] = (df["internet_service"] == "Fiber optic").astype(int)
    df["charges_per_service"] = (df["monthly_charges"]
                                 / df["num_services"].clip(lower=1)).round(2)

    components = _risk_components(df)
    df = pd.concat([df, components], axis=1)
    df["churn_risk_score"] = components.sum(axis=1).clip(0, 100).round(2)
    df["risk_segment"] = np.select(
        [df["churn_risk_score"] >= 60, df["churn_risk_score"] >= 40],
        ["High", "Medium"], default="Low")
    df["top_churn_drivers"] = df.apply(_top_drivers, axis=1)

    out = df.sort_values("churn_risk_score", ascending=False).reset_index(drop=True)
    logger.info("Built features for %d customers; segments: %s; "
                "actual churn rate %.2f%%",
                len(out), out["risk_segment"].value_counts().to_dict(),
                out["churned"].mean() * 100)
    return out


def build_kpi_mart(features: pd.DataFrame) -> pd.DataFrame:
    """Retention KPI mart: actual churn (from the Churn label) by
    contract x risk segment, for dashboarding."""
    mart = (features.groupby(["contract", "risk_segment"])
            .agg(customers=("customer_id", "count"),
                 churned_customers=("churned", "sum"),
                 avg_risk_score=("churn_risk_score", "mean"),
                 avg_monthly_charges=("monthly_charges", "mean"),
                 total_monthly_revenue=("monthly_charges", "sum"),
                 avg_tenure_months=("tenure_months", "mean"))
            .reset_index())
    mart["churn_rate_pct"] = (mart["churned_customers"] / mart["customers"] * 100).round(2)
    mart["retention_rate_pct"] = (100 - mart["churn_rate_pct"]).round(2)
    for col in ["avg_risk_score", "avg_monthly_charges", "total_monthly_revenue"]:
        mart[col] = mart[col].round(2)
    mart["avg_tenure_months"] = mart["avg_tenure_months"].round(1)
    return mart.sort_values(["contract", "risk_segment"]).reset_index(drop=True)
