"""Load stage: write cleaned/feature tables to SQLite + Power BI CSVs.

Idempotency: the schema script drops and recreates every warehouse
table, and CSV exports are overwritten, so rerunning the pipeline on
the same input produces identical row counts and contents.
"""
from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

import pandas as pd

from .config import PROJECT_ROOT

logger = logging.getLogger(__name__)
SCHEMA_PATH = PROJECT_ROOT / "sql" / "schema.sql"


def _insert(conn: sqlite3.Connection, table: str, frame: pd.DataFrame) -> int:
    cols = list(frame.columns)
    placeholders = ", ".join("?" for _ in cols)
    sql = f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({placeholders})"
    clean = frame.astype(object).where(pd.notna(frame), None)
    rows = [tuple(row) for row in clean.itertuples(index=False, name=None)]
    conn.executemany(sql, rows)
    logger.info("Loaded %-24s %6d rows", table, len(rows))
    return len(rows)


def load_warehouse(
    db_path: Path,
    cleaned: pd.DataFrame,
    features: pd.DataFrame,
    kpi_mart: pd.DataFrame,
    dq_checks: list[dict],
) -> dict[str, int]:
    """Recreate the warehouse from scratch and load all tables."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    counts: dict[str, int] = {}
    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        counts["dim_customer"] = _insert(conn, "dim_customer", cleaned)
        counts["customer_churn_features"] = _insert(
            conn, "customer_churn_features", features)
        counts["mart_churn_kpis"] = _insert(conn, "mart_churn_kpis", kpi_mart)
        checks_frame = pd.DataFrame([
            {"check_name": c["check"], "status": c["status"],
             "critical": int(c["critical"]), "detail": c["detail"]}
            for c in dq_checks
        ])
        counts["data_quality_checks"] = _insert(
            conn, "data_quality_checks", checks_frame)
        conn.commit()
    logger.info("Warehouse written to %s", db_path)
    return counts


def export_powerbi_tables(
    powerbi_dir: Path,
    cleaned: pd.DataFrame,
    features: pd.DataFrame,
    kpi_mart: pd.DataFrame,
) -> list[Path]:
    """Export dashboard-ready CSV tables for Power BI (docs/powerbi_guide.md).

    Ships CSV exports + a build guide rather than a .pbix file, so the
    dashboard can be rebuilt in any tenant.
    """
    powerbi_dir.mkdir(parents=True, exist_ok=True)
    tables = {
        "dim_customer": cleaned,
        "customer_churn_features": features,
        "mart_churn_kpis": kpi_mart,
    }
    written = []
    for name, frame in tables.items():
        path = powerbi_dir / f"{name}.csv"
        frame.to_csv(path, index=False)
        written.append(path)
        logger.info("Power BI export %-24s %6d rows -> %s",
                    name, len(frame), path.name)
    return written
