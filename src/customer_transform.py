"""Customer transformation logic: standardization, deduplication, SCD2 merge.

Pure functions mirror the Informatica mapping design (docs/) and the SQL/PL/SQL
in sql/, so the logic is unit-testable without PowerCenter or a cloud account.
The Spark SQL entry point at the bottom shows how the same transformations run
at scale on Amazon EMR / AWS Glue over 2M+ daily transactions.
"""

from __future__ import annotations

import argparse
import csv
import json
from datetime import date, timedelta
from pathlib import Path

TRACKED_ATTRIBUTES = ("full_name", "email", "segment", "city", "state", "status")
OPEN_END = "9999-12-31"


def standardize_customer(record: dict) -> dict:
    """Expression-transformation equivalent: trim, case-normalize, default."""
    return {
        "customer_id": (record.get("customer_id") or "").strip(),
        "full_name": (record.get("full_name") or "").strip().title(),
        "email": (record.get("email") or "").strip().lower(),
        "segment": ((record.get("segment") or "").strip().upper() or "UNKNOWN"),
        "city": (record.get("city") or "").strip().title(),
        "state": (record.get("state") or "").strip().upper(),
        "status": (record.get("status") or "").strip().upper(),
        "updated_at": record.get("updated_at") or "",
    }


def deduplicate_customers(records: list[dict]) -> list[dict]:
    """One row per customer_id; survivorship rule: latest updated_at wins."""
    best: dict[str, dict] = {}
    for raw in records:
        record = standardize_customer(raw)
        key = record["customer_id"]
        if not key:
            continue
        if key not in best or record["updated_at"] >= best[key]["updated_at"]:
            best[key] = record
    return [best[key] for key in sorted(best)]


def _tracked_changed(existing: dict, incoming: dict) -> bool:
    return any(
        (existing.get(attr) or "") != (incoming.get(attr) or "")
        for attr in TRACKED_ATTRIBUTES
    )


def scd2_merge(existing: list[dict], incoming: list[dict], load_date: date) -> list[dict]:
    """Merge staged customers into dim_customer with SCD Type 2 history.

    - New customer          -> insert first version (is_current=True).
    - Tracked attr changed  -> close current row, insert new version.
    - Unchanged             -> keep existing row untouched.
    Returns the full dimension after the merge.
    """
    result = [dict(row) for row in existing]
    current = {row["customer_id"]: row for row in result if row.get("is_current")}
    close_date = (load_date - timedelta(days=1)).isoformat()

    for raw in deduplicate_customers(incoming):
        customer_id = raw["customer_id"]
        existing_row = current.get(customer_id)
        if existing_row is not None and not _tracked_changed(existing_row, raw):
            continue
        if existing_row is not None:
            existing_row["effective_to"] = close_date
            existing_row["is_current"] = False
        new_row = {attr: raw[attr] for attr in ("customer_id",) + TRACKED_ATTRIBUTES}
        new_row.update(
            effective_from=load_date.isoformat(),
            effective_to=OPEN_END,
            is_current=True,
        )
        result.append(new_row)
        current[customer_id] = new_row
    return result


def conform_transactions(
    transactions: list[dict], known_customer_ids: set[str], known_product_ids: set[str]
) -> tuple[list[dict], list[dict]]:
    """Split transactions into fact-ready rows and orphans (DQ-08)."""
    valid, orphans = [], []
    seen: set[str] = set()
    for txn in transactions:
        txn_id = (txn.get("transaction_id") or "").strip()
        if txn_id in seen:  # DQ-07 duplicate transaction id
            orphans.append({**txn, "reject_rule": "DQ-07"})
            continue
        seen.add(txn_id)
        if txn.get("customer_id") not in known_customer_ids or (
            txn.get("product_id") not in known_product_ids
        ):
            orphans.append({**txn, "reject_rule": "DQ-08"})
        else:
            valid.append(txn)
    return valid, orphans


# --------------------------------------------------------------------------
# Spark SQL entry point (Amazon EMR / AWS Glue). Imported lazily so the pure
# logic above and the unit tests need no Spark installation.
# --------------------------------------------------------------------------
FACT_LOAD_SQL = """
INSERT INTO fact_customer_transactions (
    transaction_id, customer_key, product_key, date_key,
    amount, quantity, channel, status, load_date)
SELECT t.transaction_id, c.customer_key, p.product_key,
       CAST(DATE_FORMAT(t.transaction_date, 'yyyyMMdd') AS INT),
       t.amount, t.quantity, UPPER(TRIM(t.channel)),
       UPPER(TRIM(t.status)), DATE '{load_date}'
FROM stg_transaction t
JOIN dim_customer c ON c.customer_id = t.customer_id AND c.is_current = TRUE
JOIN dim_product  p ON p.product_id  = t.product_id
WHERE t.load_date = DATE '{load_date}'
  AND t.amount > 0 AND t.quantity > 0
  AND t.status IN ('COMPLETED','PENDING','REFUNDED','CANCELLED')
"""


def run_spark_job(load_date: str) -> None:  # pragma: no cover - needs EMR/Glue
    from pyspark.sql import SparkSession

    spark = SparkSession.builder.appName("customer-transaction-transform").getOrCreate()
    spark.sql(FACT_LOAD_SQL.format(load_date=load_date))
    spark.stop()


def _read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def run_demo(sample_dir: Path) -> dict:
    """Local demo on synthetic sample data: dedup, SCD2, conform, quality."""
    from data_quality import quality_report

    customers = _read_csv(sample_dir / "customers.csv")
    transactions = _read_csv(sample_dir / "transactions.csv")
    deduped = deduplicate_customers(customers)
    dimension = scd2_merge([], deduped, date.today())
    known_customers = {row["customer_id"] for row in dimension if row["is_current"]}
    known_products = {row["product_id"] for row in transactions}
    valid, orphans = conform_transactions(transactions, known_customers, known_products)
    report = quality_report(customers, transactions)
    summary = {
        "staged_customers": len(customers),
        "customers_after_dedup": len(deduped),
        "dim_customer_current_rows": sum(1 for r in dimension if r["is_current"]),
        "staged_transactions": len(transactions),
        "fact_ready_transactions": len(valid),
        "orphan_transactions": len(orphans),
        "quality": report,
    }
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", help="run on sample_data/")
    parser.add_argument("--spark-load-date", help="run Spark SQL fact load for YYYY-MM-DD")
    args = parser.parse_args()
    if args.spark_load_date:
        run_spark_job(args.spark_load_date)
    else:
        run_demo(Path(__file__).resolve().parent.parent / "sample_data")
