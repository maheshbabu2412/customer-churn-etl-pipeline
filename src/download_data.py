"""Download the Kaggle Telco Customer Churn dataset with YOUR credentials.

Dataset: "Telco Customer Churn" by blastchar
  https://www.kaggle.com/datasets/blastchar/telco-customer-churn
  slug: blastchar/telco-customer-churn
  file: WA_Fn-UseC_-Telco-Customer-Churn.csv (7,043 rows x 21 columns)

Setup (one time):
  1. Create a Kaggle account and accept the dataset's terms on its page.
  2. Kaggle -> Settings -> API -> "Create New Token" downloads kaggle.json.
  3. Place it at ~/.kaggle/kaggle.json and run:  chmod 600 ~/.kaggle/kaggle.json
     (or set KAGGLE_USERNAME / KAGGLE_KEY environment variables instead.)
  4. pip install kaggle   (or: pip install kagglehub)

Then either run this module:
    python -m src.download_data
or use the Kaggle CLI directly:
    kaggle datasets download -d blastchar/telco-customer-churn -p data/raw --unzip

Never paste your Kaggle token into chat, code, or the repo. The dataset
is gitignored and must not be committed or redistributed; data files are
(c) Original Authors (IBM sample data, via Kaggle).
"""
from __future__ import annotations

import argparse
import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path

from .config import KAGGLE_FILENAME, KAGGLE_SLUG, PROJECT_ROOT

logger = logging.getLogger(__name__)

SETUP_HELP = """Kaggle credentials / tooling not found. To download the real dataset:
  1. Kaggle account -> Settings -> API -> Create New Token (downloads kaggle.json)
  2. Save it as ~/.kaggle/kaggle.json and run: chmod 600 ~/.kaggle/kaggle.json
     (alternatively set KAGGLE_USERNAME and KAGGLE_KEY env vars)
  3. pip install kaggle        # or: pip install kagglehub
  4. python -m src.download_data
     # equivalent CLI: kaggle datasets download -d blastchar/telco-customer-churn -p data/raw --unzip
Do not paste your token into chat or commit it. Without credentials, run the
pipeline with --source fixture to use the labeled schema-identical test fixture."""


class KaggleDownloadError(RuntimeError):
    """Raised when the dataset cannot be downloaded in this environment."""


def _has_credentials() -> bool:
    return (Path.home() / ".kaggle" / "kaggle.json").exists() or bool(
        os.environ.get("KAGGLE_USERNAME") and os.environ.get("KAGGLE_KEY"))


def download_dataset(raw_dir: Path) -> Path:
    """Download via kagglehub if available, else the kaggle CLI.

    Returns the path to WA_Fn-UseC_-Telco-Customer-Churn.csv in raw_dir.
    Raises KaggleDownloadError with setup instructions when credentials
    or tooling are missing -- it never scrapes Kaggle.
    """
    raw_dir.mkdir(parents=True, exist_ok=True)
    target = raw_dir / KAGGLE_FILENAME
    if target.exists():
        logger.info("Dataset already present: %s", target)
        return target
    if not _has_credentials():
        raise KaggleDownloadError(SETUP_HELP)

    # Preferred: kagglehub (pip install kagglehub)
    try:
        import kagglehub  # type: ignore[import-not-found]

        downloaded_dir = Path(kagglehub.dataset_download(KAGGLE_SLUG))
        source_file = downloaded_dir / KAGGLE_FILENAME
        if not source_file.exists():
            candidates = list(downloaded_dir.rglob(KAGGLE_FILENAME))
            if not candidates:
                raise KaggleDownloadError(
                    f"kagglehub downloaded {KAGGLE_SLUG} but {KAGGLE_FILENAME} "
                    f"was not found under {downloaded_dir}.")
            source_file = candidates[0]
        shutil.copy2(source_file, target)
        logger.info("Downloaded %s via kagglehub -> %s", KAGGLE_SLUG, target)
        return target
    except ImportError:
        logger.info("kagglehub not installed; trying the kaggle CLI.")

    kaggle_cli = shutil.which("kaggle")
    if kaggle_cli is None:
        raise KaggleDownloadError(
            "Neither kagglehub nor the kaggle CLI is installed.\n" + SETUP_HELP)
    cmd = [kaggle_cli, "datasets", "download", "-d", KAGGLE_SLUG,
           "-p", str(raw_dir), "--unzip"]
    logger.info("Running: %s", " ".join(cmd))
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0 or not target.exists():
        raise KaggleDownloadError(
            f"Kaggle CLI download failed (exit {result.returncode}).\n"
            f"{result.stderr.strip()}\n{SETUP_HELP}")
    logger.info("Downloaded %s via kaggle CLI -> %s", KAGGLE_SLUG, target)
    return target


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
                        datefmt="%H:%M:%S")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", default=str(PROJECT_ROOT / "data" / "raw"),
                        help="Directory to download the CSV into.")
    args = parser.parse_args(argv)
    try:
        path = download_dataset(Path(args.output_dir))
    except KaggleDownloadError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(f"Dataset ready: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
