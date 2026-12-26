-- Transformation SQL / Spark SQL equivalents of the Informatica mappings.
-- Run on Amazon EMR (Spark SQL) or AWS Glue; tables registered in the Glue catalog.

-- 1) Standardize + deduplicate staged customers (latest update wins).
CREATE OR REPLACE TEMP VIEW customer_conformed AS
SELECT customer_id, full_name, email, segment, city, state, status, updated_at
FROM (
    SELECT
        TRIM(customer_id)                       AS customer_id,
        INITCAP(TRIM(full_name))                AS full_name,
        LOWER(TRIM(email))                      AS email,
        COALESCE(NULLIF(TRIM(segment), ''), 'UNKNOWN') AS segment,
        INITCAP(TRIM(city))                     AS city,
        UPPER(TRIM(state))                      AS state,
        UPPER(TRIM(status))                     AS status,
        updated_at,
        ROW_NUMBER() OVER (
            PARTITION BY TRIM(customer_id)
            ORDER BY updated_at DESC
        ) AS rn
    FROM stg_customer
    WHERE load_date = DATE '${load_date}'
)
WHERE rn = 1
  AND customer_id IS NOT NULL
  AND email LIKE '%_@_%._%';

-- 2) Resolve transaction dimension keys (2M+ rows/day) and load the fact.
INSERT INTO fact_customer_transactions (
    transaction_id, customer_key, product_key, date_key,
    amount, quantity, channel, status, load_date)
SELECT
    t.transaction_id,
    c.customer_key,
    p.product_key,
    CAST(DATE_FORMAT(t.transaction_date, 'yyyyMMdd') AS INT) AS date_key,
    t.amount,
    t.quantity,
    UPPER(TRIM(t.channel)) AS channel,
    UPPER(TRIM(t.status))  AS status,
    DATE '${load_date}'
FROM stg_transaction t
JOIN dim_customer c
  ON c.customer_id = t.customer_id AND c.is_current = TRUE
JOIN dim_product p
  ON p.product_id = t.product_id
WHERE t.load_date = DATE '${load_date}'
  AND t.amount > 0
  AND t.quantity > 0
  AND t.status IN ('COMPLETED', 'PENDING', 'REFUNDED', 'CANCELLED')
  -- idempotent replay: skip transactions already loaded
  AND NOT EXISTS (
        SELECT 1 FROM fact_customer_transactions f
         WHERE f.transaction_id = t.transaction_id);

-- 3) Daily customer rollup for reporting marts (Aggregator equivalent).
CREATE OR REPLACE VIEW mart_customer_daily AS
SELECT
    f.date_key,
    c.customer_id,
    c.segment,
    COUNT(*)        AS transaction_count,
    SUM(f.amount)   AS total_amount,
    SUM(f.quantity) AS total_quantity
FROM fact_customer_transactions f
JOIN dim_customer c ON c.customer_key = f.customer_key
WHERE f.status = 'COMPLETED'
GROUP BY f.date_key, c.customer_id, c.segment;
