"""Generate synthetic customer and transaction data for the demo.

Deterministic (fixed seed). Includes a few intentional duplicates and invalid
rows so deduplication and data quality checks have something to catch.
All data is synthetic — no real customer information.
"""

from __future__ import annotations

import argparse
import csv
import random
from datetime import date, timedelta
from pathlib import Path

FIRST = ["Ava", "Liam", "Maya", "Noah", "Priya", "Arjun", "Sara", "David", "Nina", "Omar"]
LAST = ["Sharma", "Johnson", "Patel", "Garcia", "Kim", "Brown", "Singh", "Lee", "Ali", "Novak"]
CITIES = [("Dallas", "TX"), ("Austin", "TX"), ("Denver", "CO"), ("Seattle", "WA"),
          ("Chicago", "IL"), ("Atlanta", "GA"), ("Phoenix", "AZ"), ("Boston", "MA")]
SEGMENTS = ["RETAIL", "PREMIUM", "BUSINESS"]
CHANNELS = ["ONLINE", "STORE", "MOBILE", "PARTNER"]
STATUSES = ["COMPLETED", "COMPLETED", "COMPLETED", "PENDING", "REFUNDED"]


def generate(customers: int, transactions: int, seed: int = 42) -> tuple[list[dict], list[dict]]:
    rng = random.Random(seed)
    customer_rows = []
    for i in range(1, customers + 1):
        first, last = rng.choice(FIRST), rng.choice(LAST)
        city, state = rng.choice(CITIES)
        customer_rows.append({
            "customer_id": f"CUST-{i:05d}",
            "full_name": f"{first} {last}",
            "email": f"{first.lower()}.{last.lower()}{i}@example.com",
            "segment": rng.choice(SEGMENTS),
            "city": city,
            "state": state,
            "status": "ACTIVE",
            "updated_at": f"2026-12-{rng.randint(1, 25):02d}T08:00:00",
        })
    # Intentional duplicate (older update) + one invalid email, for DQ demo.
    if customer_rows:
        duplicate = dict(customer_rows[0])
        duplicate["city"] = "Houston"
        duplicate["updated_at"] = "2026-11-01T08:00:00"
        customer_rows.append(duplicate)
        customer_rows.append({
            "customer_id": "CUST-BAD01", "full_name": "Bad Email",
            "email": "not-an-email", "segment": "RETAIL", "city": "Dallas",
            "state": "TX", "status": "ACTIVE", "updated_at": "2026-12-20T08:00:00",
        })

    base = date(2026, 12, 1)
    transaction_rows = []
    for i in range(1, transactions + 1):
        customer = rng.choice(customer_rows[:customers])
        transaction_rows.append({
            "transaction_id": f"TXN-{i:07d}",
            "customer_id": customer["customer_id"],
            "product_id": f"PROD-{rng.randint(1, 50):04d}",
            "transaction_date": (base + timedelta(days=rng.randint(0, 24))).isoformat(),
            "amount": f"{rng.uniform(5, 500):.2f}",
            "quantity": rng.randint(1, 5),
            "channel": rng.choice(CHANNELS),
            "status": rng.choice(STATUSES),
        })
    # One orphan transaction (unknown customer) for DQ-08 demo.
    transaction_rows.append({
        "transaction_id": "TXN-ORPHAN1", "customer_id": "CUST-99999",
        "product_id": "PROD-0001", "transaction_date": "2026-12-20",
        "amount": "99.99", "quantity": 1, "channel": "ONLINE", "status": "COMPLETED",
    })
    return customer_rows, transaction_rows


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--customers", type=int, default=50)
    parser.add_argument("--transactions", type=int, default=500)
    parser.add_argument("--out-dir", default=str(Path(__file__).resolve().parent.parent / "sample_data"))
    args = parser.parse_args()
    customers, transactions = generate(args.customers, args.transactions)
    out = Path(args.out_dir)
    write_csv(out / "customers.csv", customers)
    write_csv(out / "transactions.csv", transactions)
    print(f"Wrote {len(customers)} customers and {len(transactions)} transactions to {out}")
