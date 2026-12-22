"""Validation must fail loudly on critical defects."""
import unittest

import pandas as pd

from src.generate_data import generate_fixture
from src.transform import clean_telco
from src.validate import DataQualityError, validate_cleaned, validate_features
from src.features import build_features


class TestValidate(unittest.TestCase):
    def setUp(self):
        self.clean, _ = clean_telco(generate_fixture(200, seed=3).astype(str))

    def test_clean_fixture_passes_all_critical_checks(self):
        checks = validate_cleaned(self.clean)
        self.assertTrue(all(c["status"] == "pass" for c in checks if c["critical"]))

    def test_duplicate_customer_id_fails_loudly(self):
        bad = pd.concat([self.clean, self.clean.iloc[[0]]], ignore_index=True)
        with self.assertRaises(DataQualityError):
            validate_cleaned(bad)

    def test_invalid_contract_fails_loudly(self):
        bad = self.clean.copy()
        bad.loc[0, "contract"] = "Lifetime"
        with self.assertRaises(DataQualityError):
            validate_cleaned(bad)

    def test_negative_charges_fail_loudly(self):
        bad = self.clean.copy()
        bad.loc[0, "monthly_charges"] = -5.0
        with self.assertRaises(DataQualityError):
            validate_cleaned(bad)

    def test_feature_validation_passes_and_catches_bad_score(self):
        features = build_features(self.clean)
        validate_features(features)
        bad = features.copy()
        bad.loc[0, "churn_risk_score"] = 150
        with self.assertRaises(DataQualityError):
            validate_features(bad)


if __name__ == "__main__":
    unittest.main()
