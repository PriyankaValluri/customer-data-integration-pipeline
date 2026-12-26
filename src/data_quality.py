"""Data quality rules and accuracy calculation.

Pure-Python implementation of the rule catalog in docs/data_quality_rules.md.
No cloud dependencies, so the rules are unit-testable anywhere. The same rules
run warehouse-side in sql/02_plsql_customer_merge.sql and
sql/04_reconciliation_accuracy.sql.
"""

from __future__ import annotations

import re
from datetime import date

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
VALID_STATUSES = {"COMPLETED", "PENDING", "REFUNDED", "CANCELLED"}
VALID_CHANNELS = {"ONLINE", "STORE", "MOBILE", "PARTNER"}
VALID_SEGMENTS = {"RETAIL", "PREMIUM", "BUSINESS", "UNKNOWN"}


def normalize_email(value: str | None) -> str:
    return (value or "").strip().lower()


def is_valid_email(value: str | None) -> bool:
    return bool(EMAIL_RE.match(normalize_email(value)))


def validate_customer(record: dict) -> list[str]:
    """Return DQ rule ids violated by a staged customer record."""
    issues: list[str] = []
    if not (record.get("customer_id") or "").strip():
        issues.append("DQ-01")  # completeness: missing natural key
    if not is_valid_email(record.get("email")):
        issues.append("DQ-02")  # validity: email format
    segment = (record.get("segment") or "UNKNOWN").strip().upper()
    if segment not in VALID_SEGMENTS:
        issues.append("DQ-09")  # consistency: unknown segment
    return issues


def validate_transaction(record: dict, today: date | None = None) -> list[str]:
    """Return DQ rule ids violated by a staged transaction record."""
    issues: list[str] = []
    if not (record.get("transaction_id") or "").strip():
        issues.append("DQ-01")
    try:
        amount = float(record.get("amount"))
        quantity = int(record.get("quantity"))
        if amount <= 0 or quantity <= 0:
            issues.append("DQ-03")  # validity: amount/quantity
    except (TypeError, ValueError):
        issues.append("DQ-03")
    if (record.get("status") or "").strip().upper() not in VALID_STATUSES:
        issues.append("DQ-04")  # validity: status code list
    txn_date = record.get("transaction_date")
    if isinstance(txn_date, str):
        try:
            txn_date = date.fromisoformat(txn_date)
        except ValueError:
            txn_date = None
    if not isinstance(txn_date, date) or txn_date < date(2000, 1, 1) or (
        today is not None and txn_date > today
    ):
        issues.append("DQ-05")  # validity: date range
    if (record.get("channel") or "").strip().upper() not in VALID_CHANNELS:
        issues.append("DQ-09")  # consistency: unknown channel
    return issues


def calculate_accuracy(total_records: int, rejected_records: int) -> float:
    """Accuracy % = valid, reconciled records / total records received."""
    if total_records <= 0:
        return 100.0
    rejected = min(max(rejected_records, 0), total_records)
    return round(100.0 * (total_records - rejected) / total_records, 3)


def quality_report(customers: list[dict], transactions: list[dict]) -> dict:
    """Validate a load and summarize rejects by rule plus overall accuracy."""
    rejects: dict[str, int] = {}
    rejected_records = 0
    for record in customers:
        issues = validate_customer(record)
        if issues:
            rejected_records += 1
            for rule in issues:
                rejects[rule] = rejects.get(rule, 0) + 1
    for record in transactions:
        issues = validate_transaction(record)
        if issues:
            rejected_records += 1
            for rule in issues:
                rejects[rule] = rejects.get(rule, 0) + 1
    total = len(customers) + len(transactions)
    return {
        "total_records": total,
        "rejected_records": rejected_records,
        "accuracy_pct": calculate_accuracy(total, rejected_records),
        "rejects_by_rule": dict(sorted(rejects.items())),
    }
