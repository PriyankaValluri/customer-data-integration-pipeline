"""Unit tests: deduplication, SCD2 merge, DQ rules, accuracy calculation."""

import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from customer_transform import conform_transactions, deduplicate_customers, scd2_merge
from data_quality import calculate_accuracy, quality_report, validate_customer, validate_transaction


def customer(cid="CUST-00001", city="Dallas", updated="2026-12-01T08:00:00", **over):
    row = {
        "customer_id": cid, "full_name": "Ava Sharma",
        "email": "ava.sharma1@example.com", "segment": "RETAIL",
        "city": city, "state": "TX", "status": "ACTIVE", "updated_at": updated,
    }
    row.update(over)
    return row


class TestDeduplication(unittest.TestCase):
    def test_latest_update_wins(self):
        rows = [customer(city="Houston", updated="2026-11-01T08:00:00"),
                customer(city="Dallas", updated="2026-12-01T08:00:00")]
        result = deduplicate_customers(rows)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["city"], "Dallas")

    def test_standardizes_email_and_segment(self):
        result = deduplicate_customers([customer(email="  AVA@Example.COM ", segment="")])
        self.assertEqual(result[0]["email"], "ava@example.com")
        self.assertEqual(result[0]["segment"], "UNKNOWN")

    def test_blank_key_dropped(self):
        self.assertEqual(deduplicate_customers([customer(cid="  ")]), [])


class TestScd2Merge(unittest.TestCase):
    def test_new_customer_inserted_current(self):
        dim = scd2_merge([], [customer()], date(2026, 12, 26))
        self.assertEqual(len(dim), 1)
        self.assertTrue(dim[0]["is_current"])
        self.assertEqual(dim[0]["effective_from"], "2026-12-26")
        self.assertEqual(dim[0]["effective_to"], "9999-12-31")

    def test_changed_attribute_creates_new_version(self):
        dim = scd2_merge([], [customer(city="Dallas")], date(2026, 12, 1))
        dim = scd2_merge(dim, [customer(city="Austin")], date(2026, 12, 26))
        self.assertEqual(len(dim), 2)
        current = [r for r in dim if r["is_current"]]
        self.assertEqual(len(current), 1)
        self.assertEqual(current[0]["city"], "Austin")
        closed = [r for r in dim if not r["is_current"]][0]
        self.assertEqual(closed["effective_to"], "2026-12-25")

    def test_unchanged_customer_no_new_version(self):
        dim = scd2_merge([], [customer()], date(2026, 12, 1))
        dim = scd2_merge(dim, [customer()], date(2026, 12, 26))
        self.assertEqual(len(dim), 1)


class TestDataQuality(unittest.TestCase):
    def test_valid_customer_passes(self):
        self.assertEqual(validate_customer(customer()), [])

    def test_bad_email_flagged(self):
        self.assertIn("DQ-02", validate_customer(customer(email="not-an-email")))

    def test_bad_transaction_flagged(self):
        txn = {"transaction_id": "TXN-1", "amount": "-5", "quantity": 0,
               "status": "UNKNOWN", "channel": "ONLINE",
               "transaction_date": "2026-12-20"}
        issues = validate_transaction(txn)
        self.assertIn("DQ-03", issues)
        self.assertIn("DQ-04", issues)

    def test_accuracy_calculation(self):
        self.assertEqual(calculate_accuracy(1000, 10), 99.0)
        self.assertEqual(calculate_accuracy(0, 0), 100.0)
        self.assertEqual(calculate_accuracy(2000000, 20000), 99.0)

    def test_quality_report_counts_rejects(self):
        report = quality_report([customer(), customer(cid="CUST-2", email="bad")], [])
        self.assertEqual(report["total_records"], 2)
        self.assertEqual(report["rejected_records"], 1)
        self.assertEqual(report["accuracy_pct"], 50.0)


class TestConformTransactions(unittest.TestCase):
    def test_orphan_and_duplicate_routed(self):
        txns = [
            {"transaction_id": "TXN-1", "customer_id": "CUST-00001", "product_id": "PROD-0001"},
            {"transaction_id": "TXN-1", "customer_id": "CUST-00001", "product_id": "PROD-0001"},
            {"transaction_id": "TXN-2", "customer_id": "CUST-99999", "product_id": "PROD-0001"},
        ]
        valid, orphans = conform_transactions(txns, {"CUST-00001"}, {"PROD-0001"})
        self.assertEqual(len(valid), 1)
        self.assertEqual({o["reject_rule"] for o in orphans}, {"DQ-07", "DQ-08"})


if __name__ == "__main__":
    unittest.main()
