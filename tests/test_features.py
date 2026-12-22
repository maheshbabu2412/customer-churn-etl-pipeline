"""Feature-engineering tests on the Telco columns."""
import unittest

import pandas as pd

from src.features import build_features, build_kpi_mart, tenure_band
from src.generate_data import generate_fixture
from src.transform import clean_telco
from tests.test_transform import raw_row


class TestFeatures(unittest.TestCase):
    def test_tenure_bands(self):
        bands = tenure_band(pd.Series([0, 12, 13, 24, 25, 48, 49, 72]))
        self.assertEqual(list(bands), [
            "0-12 months", "0-12 months", "13-24 months", "13-24 months",
            "25-48 months", "25-48 months", "49+ months", "49+ months"])

    def test_avg_monthly_charge_and_service_count(self):
        raw = pd.DataFrame([raw_row(
            tenure="10", MonthlyCharges="50.00", TotalCharges="480.00",
            OnlineSecurity="Yes", TechSupport="Yes", StreamingTV="Yes")])
        clean, _ = clean_telco(raw)
        features = build_features(clean)
        row = features.iloc[0]
        self.assertEqual(row["avg_monthly_charge"], 48.0)
        # phone + internet + 3 add-ons (multiple lines = No)
        self.assertEqual(row["num_services"], 5)
        self.assertEqual(row["num_addon_services"], 3)

    def test_month_to_month_scores_higher_than_two_year(self):
        raw = pd.DataFrame([
            raw_row(customerID="A", Contract="Month-to-month", tenure="2"),
            raw_row(customerID="B", Contract="Two year", tenure="60"),
        ])
        clean, _ = clean_telco(raw)
        features = build_features(clean).set_index("customer_id")
        self.assertGreater(features.loc["A", "churn_risk_score"],
                           features.loc["B", "churn_risk_score"])
        self.assertIn("month-to-month", features.loc["A", "top_churn_drivers"])

    def test_kpi_mart_uses_actual_churn_label(self):
        clean, _ = clean_telco(generate_fixture(300, seed=11).astype(str))
        features = build_features(clean)
        mart = build_kpi_mart(features)
        self.assertEqual(mart["customers"].sum(), len(features))
        self.assertEqual(mart["churned_customers"].sum(), int(features["churned"].sum()))
        self.assertTrue(mart["churn_rate_pct"].between(0, 100).all())
        self.assertTrue(((mart["churn_rate_pct"] + mart["retention_rate_pct"])
                         .sub(100).abs() < 0.01).all())


if __name__ == "__main__":
    unittest.main()
