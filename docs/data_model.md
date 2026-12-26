# Data Model — Star Schema Warehouse

## Design goals

- One trusted customer view across relational and cloud sources.
- Scalable reporting: fast, consistent queries as transaction volume grows (2M+ daily).
- Full customer history for point-in-time reporting.

## Tables

### Staging
- `stg_customer` — conformed customer records per load, with `load_date` and source system.
- `stg_transaction` — conformed daily transactions awaiting dimension-key resolution.
- `stg_reject` — rejected rows with reason codes for review and replay.

### Dimensions
- **`dim_customer` (SCD Type 2)** — surrogate key `customer_key`, natural key
  `customer_id`, tracked attributes (full name, email, segment, city, state, status),
  `effective_from`, `effective_to`, `is_current`. Exactly one current row per customer.
- **`dim_product`** — product natural key, name, category, brand.
- **`dim_date`** — calendar dimension: date key (`YYYYMMDD`), year, quarter, month,
  month name, day of week, weekend flag.

### Fact
- **`fact_customer_transactions`** — grain: one row per transaction. Foreign keys to
  customer/product/date, degenerate `transaction_id`, measures `amount` and `quantity`,
  attributes `channel` and `status`. Partitioned by transaction date; sort/cluster keys
  on `customer_key` and `product_key`.

### Audit
- **`load_audit`** — one row per pipeline run: load date, source/staging/warehouse row
  counts, rejected count, calculated accuracy, start/end timestamps, status.

## SCD Type 2 rules

1. Incoming customer not in dimension → insert version 1, `is_current = true`.
2. Tracked attribute changed → close current row the day before the load date, insert
   new version effective on the load date.
3. No tracked change → no write.
4. Late-arriving customer referenced by a transaction → inferred member row created so
   the fact load never fails; attributes backfilled when the customer record arrives.

## Reporting marts

- **Customer 360** — current customer attributes + lifetime/daily transaction aggregates.
- **Sales by segment/channel** — fact joined to current dimensions, pre-aggregated daily.
- **Data quality scorecard** — accuracy, reject reasons, and reconciliation results per load.
