"""Pipeline configuration: CLI arguments with environment-variable fallbacks."""
from __future__ import annotations

import argparse
import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
KAGGLE_SLUG = "blastchar/telco-customer-churn"
KAGGLE_FILENAME = "WA_Fn-UseC_-Telco-Customer-Churn.csv"


@dataclass(frozen=True)
class PipelineConfig:
    data_dir: Path = PROJECT_ROOT / "data"
    db_path: Path = PROJECT_ROOT / "data" / "warehouse" / "churn_warehouse.db"
    input_file: Path | None = None
    source: str = "auto"  # auto | kaggle | fixture
    fixture_rows: int = 600
    seed: int = 42

    @property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def kaggle_file(self) -> Path:
        return self.input_file or (self.raw_dir / KAGGLE_FILENAME)

    @property
    def fixture_file(self) -> Path:
        return self.raw_dir / "telco_customer_churn_TEST_FIXTURE.csv"

    @property
    def powerbi_dir(self) -> Path:
        return self.data_dir / "processed" / "powerbi"

    @property
    def report_path(self) -> Path:
        return self.data_dir / "reports" / "data_quality_report.json"


def parse_args(argv: list[str] | None = None) -> PipelineConfig:
    parser = argparse.ArgumentParser(
        description="Customer churn ETL pipeline for the Kaggle Telco Customer "
        "Churn dataset (blastchar/telco-customer-churn)."
    )
    parser.add_argument(
        "--data-dir",
        default=os.environ.get("CHURN_DATA_DIR", str(PROJECT_ROOT / "data")),
        help="Base data directory (env: CHURN_DATA_DIR).",
    )
    parser.add_argument(
        "--db-path",
        default=os.environ.get("CHURN_DB_PATH"),
        help="SQLite warehouse path (env: CHURN_DB_PATH).",
    )
    parser.add_argument(
        "--input-file",
        default=os.environ.get("CHURN_INPUT_FILE"),
        help=f"Path to {KAGGLE_FILENAME} if it is not in <data-dir>/raw/.",
    )
    parser.add_argument(
        "--source",
        choices=["auto", "kaggle", "fixture"],
        default=os.environ.get("CHURN_SOURCE", "auto"),
        help="auto: use the Kaggle file if present, else a labeled test fixture. "
        "kaggle: download via your Kaggle credentials (fails loudly without them). "
        "fixture: always use the schema-identical test fixture.",
    )
    parser.add_argument(
        "--fixture-rows",
        type=int,
        default=int(os.environ.get("CHURN_FIXTURE_ROWS", "600")),
        help="Rows in the test fixture (env: CHURN_FIXTURE_ROWS).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=int(os.environ.get("CHURN_SEED", "42")),
        help="Random seed for the test-fixture generator (env: CHURN_SEED).",
    )
    args = parser.parse_args(argv)
    data_dir = Path(args.data_dir)
    return PipelineConfig(
        data_dir=data_dir,
        db_path=Path(args.db_path) if args.db_path
        else data_dir / "warehouse" / "churn_warehouse.db",
        input_file=Path(args.input_file) if args.input_file else None,
        source=args.source,
        fixture_rows=args.fixture_rows,
        seed=args.seed,
    )
