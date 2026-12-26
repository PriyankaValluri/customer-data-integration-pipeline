# Runbook — Operations

## Daily schedule

1. Source arrival checks (relational extract readiness + cloud transaction files).
2. Informatica workflow: customer/transaction/reference extracts in parallel.
3. Staging loads, SCD2 dimension merge, Spark SQL transaction transform on EMR.
4. Fact load, then reconciliation + accuracy gate.
5. Publish reporting marts; send success summary with counts and accuracy.

## Monitoring

- Workflow/session status in Informatica Workflow Monitor; session logs retained per run.
- `load_audit` row per run: counts, rejects, accuracy, duration, status.
- Alerts: session failure, accuracy below threshold, reconciliation mismatch, late source.

## Common issues

| Symptom | Likely cause | Action |
|---|---|---|
| Extract returns 0 rows | Watermark already advanced / source delay | Check watermark parameter and source readiness; reset watermark to re-extract |
| Reject spike (DQ-02/DQ-04) | Source format or code-list change | Review reject reasons with source owner; update mapping/reference data; replay rejects |
| Orphan transactions (DQ-08) | Customer feed late | Inferred members keep fact loading; backfill when customer arrives |
| Slow session | Cache spill, full extract, skewed join | Check session log statistics; tune caches, confirm incremental filter, repartition Spark job |
| Accuracy below threshold | Any of the above | Hold mart publish, fix, replay, re-run reconciliation |

## Recovery

- Pipeline is idempotent: re-running a load date replaces that date's staging/fact
  partition and re-merges dimensions without duplicates.
- Restart from the failed session; watermarks advance only after a successful load.
- S3 landing zone keeps every raw load (partitioned by date) for audit and replay.

## Security operations

- IAM roles per job (ETL, Glue, EMR) with least privilege; KMS-encrypted S3 and warehouse.
- Sensitive fields masked outside production; access reviewed against organization standards.
