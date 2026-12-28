"""Run the raw SQL reports stored in app/sql/reports.sql."""

import re
from datetime import datetime
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from sqlalchemy.orm import Session

SQL_FILE = Path(__file__).resolve().parents[1] / "sql" / "reports.sql"


@lru_cache
def load_reports() -> dict[str, dict]:
    reports = {}
    for block in SQL_FILE.read_text(encoding="utf-8").split("-- report: ")[1:]:
        header, sql = block.split("\n", 1)
        key, title, concepts = (part.strip() for part in header.split("|"))
        reports[key] = {"key": key, "title": title, "concepts": concepts, "sql": sql.strip()}
    return reports


def _plain(value):
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, datetime):
        return value.isoformat() + "Z"
    return value


def run_report(db: Session, key: str) -> dict:
    """The key only selects a query written by us, so users cannot inject SQL."""
    report = load_reports()[key]
    # no_parameters sends the text as it is, so % in DATE_FORMAT is not read as a placeholder.
    sql = re.sub(r";\s*$", "", report["sql"])
    result = db.connection().exec_driver_sql(sql, execution_options={"no_parameters": True})
    return {**report, "columns": list(result.keys()), "rows": [[_plain(v) for v in row] for row in result]}
