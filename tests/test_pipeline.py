"""End-to-end pipeline test on the fixture, including idempotency."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from src.config import PipelineConfig
from src.download_data import KaggleDownloadError, download_dataset
from src.pipeline import run


class TestPipeline(unittest.TestCase):
    def test_fixture_run_and_idempotent_rerun(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            config = PipelineConfig(
                data_dir=data_dir,
                db_path=data_dir / "warehouse" / "churn_warehouse.db",
                source="fixture", fixture_rows=250, seed=5)

            first = run(config)
            self.assertEqual(first["data_source"],
                             "test_fixture_schema_identical_NOT_kaggle")
            self.assertEqual(first["customers"], 250)
            self.assertEqual(first["checks_failed"], 0)

            second = run(config)
            self.assertEqual(first["warehouse_row_counts"],
                             second["warehouse_row_counts"])
            self.assertEqual(first["actual_churn_rate_pct"],
                             second["actual_churn_rate_pct"])

            with sqlite3.connect(config.db_path) as conn:
                counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                          for t in first["warehouse_row_counts"]}
            self.assertEqual(counts, first["warehouse_row_counts"])

            report = json.loads(config.report_path.read_text(encoding="utf-8"))
            self.assertEqual(report["customers"], 250)
            for name in ["dim_customer", "customer_churn_features", "mart_churn_kpis"]:
                self.assertTrue((config.powerbi_dir / f"{name}.csv").exists())

    def test_kaggle_download_without_credentials_fails_with_instructions(self):
        # No credentials in the test environment: must fail loudly with
        # setup help, never scrape or silently substitute data.
        import os
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(os.environ, {}, clear=True), \
                    patch("src.download_data.Path.home", return_value=Path(tmp)):
                with self.assertRaises(KaggleDownloadError) as ctx:
                    download_dataset(Path(tmp) / "raw")
            self.assertIn("kaggle.json", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
