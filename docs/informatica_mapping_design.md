# Informatica PowerCenter — Mapping & Workflow Design

Design documentation for the Customer Data Integration and Transformation Pipeline.
This describes the mapping and workflow design from the project; equivalent transformation
logic is implemented in `sql/` and `src/` so it can be reviewed and run without a
PowerCenter installation.

## Mappings

### m_customer_integration
Integrates customer records from relational sources into staging, conformed and deduplicated.

| Stage | Transformation | Purpose |
|---|---|---|
| Extract | Source Qualifier (SQL override) | Incremental extract using `updated_at > last_watermark`; filter inactive/test accounts at source |
| Cleanse | Expression | Trim/case-normalize name and email, standardize city/state, derive `is_valid_email`, default segment to `UNKNOWN` |
| Enrich | Lookup (cached) | Resolve segment and region reference data; lookup existing `dim_customer` current row by natural key |
| Combine | Joiner (sorted input) | Join customer master with account summary on `customer_id` |
| Validate | Router | Valid rows → staging target; invalid rows (missing key, bad email) → reject target with reason code |
| Load | Update Strategy | `DD_INSERT` for new customers, `DD_UPDATE` path hands changed rows to the SCD2 merge |

### m_transaction_integration
Loads daily transactions from cloud-based sources into staging for Spark SQL processing.

| Stage | Transformation | Purpose |
|---|---|---|
| Extract | Source Qualifier | Daily partition extract; push date filter to source |
| Cleanse | Expression | Currency/amount normalization, status standardization, channel mapping |
| Enrich | Lookup | Validate `customer_id` and `product_id` exist; flag orphans |
| Rollup | Aggregator | Daily customer transaction count and amount for control totals |
| Validate | Router | Valid → staging + S3 landing; orphan/invalid → exception target |
| Load | Update Strategy | Insert-only into staging; duplicates blocked by transaction-id check |

### m_dim_customer_scd2
Hands staged customers to the warehouse merge (PL/SQL package in
`sql/02_plsql_customer_merge.sql`, Spark equivalent in `src/customer_transform.py`):

- Compare tracked attributes (name, email, segment, city, state, status) with the
  current dimension row.
- Changed → close current row (`effective_to = load_date - 1`, `is_current = false`)
  and insert a new version.
- New customer → insert first version.
- Unchanged → no write (keeps the load fast and the history clean).

## Workflow design

```mermaid
flowchart TD
    START([Daily schedule]) --> PAR{Parallel sessions}
    PAR --> S1[s_customer_extract]
    PAR --> S2[s_transaction_extract]
    PAR --> S3[s_reference_data]
    S1 --> S4[s_customer_staging_load]
    S2 --> S5[s_transaction_staging_load]
    S3 --> S4
    S4 --> S6[s_dim_customer_scd2_merge]
    S5 --> S7[s_spark_transaction_transform<br/>EMR / Glue]
    S6 --> S8[s_fact_load]
    S7 --> S8
    S8 --> S9[s_reconciliation_accuracy]
    S9 -->|accuracy >= threshold| OK([Publish marts + success mail])
    S9 -->|below threshold| HOLD([Hold publish + alert])
```

- **Scheduling:** daily batch window; event/wait tasks check source file arrival before extract sessions start.
- **Session settings:** commit interval tuned per target; Lookup/Joiner caches sized for customer volume; sorted-input Joiner to avoid cache spill; pushdown optimization where the target database can do the work.
- **Parameters:** `$LastWatermark`, `$LoadDate`, source/target connections, and reject-file paths are workflow parameters — no hard-coded values in mappings.
- **Dependencies:** dimension merge completes before fact load so every fact row resolves to a surrogate key; reconciliation is the final gate before marts are published.

## Error handling and reject files

- Every mapping writes rejected rows to a reject target/file with source key, reason code, and load date.
- Session logs and reject counts are captured in the load audit table.
- Rejected rows are reviewed with source owners, corrected, and **replayed** through the same mapping — the pipeline is idempotent, so replay never creates duplicates.
- A failed session stops downstream tasks; restart picks up from the failed session using the stored watermark, not from the beginning.

## Performance notes (30% execution-time reduction)

- Incremental watermark extracts instead of full-table pulls.
- Source Qualifier SQL overrides push filters/joins to the source database.
- Heavy transaction logic moved to Spark SQL on EMR; Informatica orchestrates and loads.
- Parallel sessions for independent sources; sorted Joiner inputs; tuned caches and commit intervals.
