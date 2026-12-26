# Data Quality Rules & Accuracy Method

Goal: identify and resolve inconsistencies before data reaches reporting, so the
warehouse meets organization standards. The pipeline sustained **99% data accuracy**
over 2M+ daily transactions.

## Rule catalog

| # | Category | Rule | Action on failure |
|---|---|---|---|
| DQ-01 | Completeness | `customer_id` / `transaction_id` present | Reject row |
| DQ-02 | Validity | Email matches basic format | Reject customer row |
| DQ-03 | Validity | Transaction `amount > 0`, `quantity > 0` | Reject transaction row |
| DQ-04 | Validity | `status` in (COMPLETED, PENDING, REFUNDED, CANCELLED) | Reject row |
| DQ-05 | Validity | Transaction date not in the future, not before 2000-01-01 | Reject row |
| DQ-06 | Uniqueness | One current `dim_customer` row per `customer_id` | Block publish, alert |
| DQ-07 | Uniqueness | No duplicate `transaction_id` in fact | Deduplicate, log count |
| DQ-08 | Consistency | Every fact row resolves to customer/product/date keys | Orphan → exception table |
| DQ-09 | Consistency | Segment/channel values in reference lists | Default to UNKNOWN, log |
| DQ-10 | Reconciliation | Source count = staging count + rejects | Hold publish if mismatch |
| DQ-11 | Reconciliation | Source amount total = warehouse amount total (tolerance 0.01) | Hold publish if mismatch |
| DQ-12 | Freshness | Daily load completes inside the batch window | Alert on delay |

## Accuracy calculation

```text
accuracy_pct = 100 * (records loaded and reconciled) / (total records received)
```

Calculated per load and stored in `load_audit` (see
`sql/04_reconciliation_accuracy.sql` and `src/data_quality.py`). Rejected and
unreconciled records count against accuracy until they are fixed and replayed.

## Issue resolution process

1. Rejects land in `stg_reject` / reject files with reason codes (DQ rule id).
2. Daily quality report shared with source-system owners.
3. Root cause fixed at source or in mapping logic; corrected rows replayed through the
   same idempotent pipeline.
4. Recurring issues become new DQ rules or source-side validations.
