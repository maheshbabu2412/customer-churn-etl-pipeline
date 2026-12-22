"""Pipeline entry point: extract -> transform -> validate -> features -> load.

Primary data source: Kaggle Telco Customer Churn
(blastchar/telco-customer-churn). Source resolution:
  --source kaggle   download with your Kaggle credentials (fails loudly
                    with setup instructions if they are missing)
  --source fixture  schema-identical fabricated test fixture
  --source auto     use data/raw/WA_Fn-UseC_-Telco-Customer-Churn.csv if
                    present, otherwise fall back to the test fixture
                    with a loud warning (numbers are then fixture
                    numbers, NOT Kaggle results)

Usage:
    python -m src.pipeline [--source auto|kaggle|fixture]
    python run_pipeline.py
"""
from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

from .config import PipelineConfig, parse_args
from .download_data import download_dataset
from .extract import extract
from .features import build_features, build_kpi_mart
from .generate_data import write_fixture
from .load import export_powerbi_tables, load_warehouse
from .transform import transform
from .validate import validate_cleaned, validate_features

logger = logging.getLogger(__name__)


def resolve_input(config: PipelineConfig) -> tuple[Path, str]:
    """Return (csv_path, data_source_label) for the requested source."""
    if config.source == "kaggle":
        return download_dataset(config.raw_dir), "kaggle:blastchar/telco-customer-churn"
    if config.source == "fixture":
        return (write_fixture(config.fixture_file, config.fixture_rows, config.seed),
                "test_fixture_schema_identical_NOT_kaggle")
    # auto
    if config.kaggle_file.exists():
        logger.info("Using Kaggle Telco file found at %s", config.kaggle_file)
        return config.kaggle_file, "kaggle_file_present:blastchar/telco-customer-churn"
    logger.warning(
        "Kaggle file not found at %s -- falling back to the labeled TEST "
        "FIXTURE. Run `python -m src.download_data` with your Kaggle "
        "credentials for real data; fixture numbers are not Kaggle results.",
        config.kaggle_file)
    return (write_fixture(config.fixture_file, config.fixture_rows, config.seed),
            "test_fixture_schema_identical_NOT_kaggle")


def run(config: PipelineConfig) -> dict:
    """Execute the full ETL and return a summary dict (also the DQ report)."""
    csv_path, data_source = resolve_input(config)
    raw = extract(csv_path)
    cleaned, cleansing_stats = transform(raw)
    dq_checks = validate_cleaned(cleaned)          # raises on critical failure
    features = build_features(cleaned)
    dq_checks += validate_features(features)       # raises on critical failure
    kpi_mart = build_kpi_mart(features)

    row_counts = load_warehouse(config.db_path, cleaned, features, kpi_mart, dq_checks)
    export_powerbi_tables(config.powerbi_dir, cleaned, features, kpi_mart)

    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "data_source": data_source,
        "input_file": str(csv_path),
        "cleansing": cleansing_stats,
        "checks": dq_checks,
        "checks_passed": sum(c["status"] == "pass" for c in dq_checks),
        "checks_failed": sum(c["status"] == "fail" for c in dq_checks),
        "warehouse_row_counts": row_counts,
        "customers": int(len(features)),
        "churned_customers": int(features["churned"].sum()),
        "actual_churn_rate_pct": round(float(features["churned"].mean() * 100), 2),
        "risk_segments": {k: int(v) for k, v in
                          features["risk_segment"].value_counts().items()},
        "actual_churn_rate_by_segment_pct": {
            k: round(float(v * 100), 2) for k, v in
            features.groupby("risk_segment")["churned"].mean().items()},
    }
    config.report_path.parent.mkdir(parents=True, exist_ok=True)
    config.report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    logger.info("Data-quality report written to %s", config.report_path)
    logger.info("Pipeline complete [%s]: %d customers, actual churn rate %.2f%%, "
                "segments %s", data_source, report["customers"],
                report["actual_churn_rate_pct"], report["risk_segments"])
    return report


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
                        datefmt="%H:%M:%S")
    config = parse_args(argv)
    try:
        run(config)
    except Exception:
        logger.exception("Pipeline failed")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
