"""Cleansing tests, including the Telco dataset's known quirks."""
import unittest

import pandas as pd

from src.extract import EXPECTED_COLUMNS
from src.generate_data import generate_fixture
from src.transform import clean_telco


def raw_row(**overrides):
    row = {
        "customerID": "0001-TEST", "gender": "Female", "SeniorCitizen": "0",
        "Partner": "Yes", "Dependents": "No", "tenure": "12",
        "PhoneService": "Yes", "MultipleLines": "No",
        "InternetService": "DSL", "OnlineSecurity": "Yes",
        "OnlineBackup": "No", "DeviceProtection": "No", "TechSupport": "Yes",
        "StreamingTV": "No", "StreamingMovies": "No",
        "Contract": "Month-to-month", "PaperlessBilling": "Yes",
        "PaymentMethod": "Electronic check", "MonthlyCharges": "50.00",
        "TotalCharges": "600.00", "Churn": "No",
    }
    row.update(overrides)
    return row


class TestCleanTelco(unittest.TestCase):
    def test_blank_total_charges_tenure_zero_imputed_zero_and_flagged(self):
        raw = pd.DataFrame([raw_row(tenure="0", TotalCharges="")])
        clean, stats = clean_telco(raw)
        self.assertEqual(stats["blank_total_charges"], 1)
        self.assertEqual(clean.loc[0, "total_charges"], 0.0)
        self.assertEqual(clean.loc[0, "total_charges_was_blank"], 1)

    def test_blank_total_charges_with_tenure_imputed_from_monthly(self):
        raw = pd.DataFrame([raw_row(tenure="10", MonthlyCharges="40.00",
                                    TotalCharges="  ")])
        clean, _ = clean_telco(raw)
        self.assertEqual(clean.loc[0, "total_charges"], 400.0)

    def test_duplicates_whitespace_and_casing_fixed(self):
        raw = pd.DataFrame([
            raw_row(Partner=" yes ", Contract=" Month-to-month "),
            raw_row(),  # duplicate customerID
            raw_row(customerID="0002-TEST", Churn="yes"),
        ])
        clean, stats = clean_telco(raw)
        self.assertEqual(stats["duplicate_customer_id_removed"], 1)
        self.assertEqual(len(clean), 2)
        self.assertEqual(set(clean["partner"]), {"Yes"})
        self.assertEqual(set(clean["contract"]), {"Month-to-month"})
        self.assertEqual(clean.set_index("customer_id").loc["0002-TEST", "churned"], 1)

    def test_no_internet_service_preserved(self):
        raw = pd.DataFrame([raw_row(
            InternetService="No", OnlineSecurity="No internet service",
            TechSupport="No internet service")])
        clean, _ = clean_telco(raw)
        self.assertEqual(clean.loc[0, "online_security"], "No internet service")

    def test_invalid_rows_dropped_and_counted(self):
        raw = pd.DataFrame([
            raw_row(),
            raw_row(customerID="0002-TEST", tenure="-3"),
            raw_row(customerID="0003-TEST", MonthlyCharges="abc"),
            raw_row(customerID="0004-TEST", Churn="Maybe"),
            raw_row(customerID=""),
        ])
        clean, stats = clean_telco(raw)
        self.assertEqual(len(clean), 1)
        self.assertEqual(stats["missing_customer_id_dropped"], 1)
        self.assertEqual(stats["invalid_churn_label_dropped"], 1)

    def test_fixture_is_schema_identical_with_quirks(self):
        fixture = generate_fixture(n_rows=200, seed=7)
        self.assertEqual(list(fixture.columns), EXPECTED_COLUMNS)
        self.assertTrue((fixture["TotalCharges"] == "").any(),
                        "fixture must reproduce blank TotalCharges")
        self.assertIn("No internet service",
                      set(fixture["OnlineSecurity"].unique()))
        clean, _ = clean_telco(fixture.astype(str))
        self.assertTrue(clean["customer_id"].is_unique)
        self.assertFalse(clean["total_charges"].isna().any())


if __name__ == "__main__":
    unittest.main()
