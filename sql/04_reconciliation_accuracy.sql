-- Reconciliation and accuracy checks per load.
-- Replace ${load_date} with the pipeline load date.

-- 1) Row-count reconciliation: source staging vs. warehouse vs. rejects.
SELECT
    (SELECT COUNT(*) FROM stg_customer    WHERE load_date = DATE '${load_date}') AS staged_customers,
    (SELECT COUNT(*) FROM stg_transaction WHERE load_date = DATE '${load_date}') AS staged_transactions,
    (SELECT COUNT(*) FROM fact_customer_transactions
      WHERE load_date = DATE '${load_date}')                                     AS loaded_transactions,
    (SELECT COUNT(*) FROM stg_reject      WHERE load_date = DATE '${load_date}') AS rejected_records;

-- 2) Amount reconciliation: staged valid amount vs. fact amount.
SELECT
    (SELECT COALESCE(SUM(amount), 0) FROM stg_transaction
      WHERE load_date = DATE '${load_date}'
        AND amount > 0 AND quantity > 0
        AND status IN ('COMPLETED','PENDING','REFUNDED','CANCELLED')) AS staged_amount,
    (SELECT COALESCE(SUM(amount), 0) FROM fact_customer_transactions
      WHERE load_date = DATE '${load_date}')                          AS fact_amount;

-- 3) Accuracy percentage for the load (target: 99%+).
SELECT
    CASE WHEN total = 0 THEN 100.0
         ELSE ROUND(100.0 * (total - rejected) / total, 3)
    END AS accuracy_pct
FROM (
    SELECT
        (SELECT COUNT(*) FROM stg_customer    WHERE load_date = DATE '${load_date}')
      + (SELECT COUNT(*) FROM stg_transaction WHERE load_date = DATE '${load_date}') AS total,
        (SELECT COUNT(*) FROM stg_reject      WHERE load_date = DATE '${load_date}') AS rejected
) counts;

-- 4) Uniqueness guard: exactly one current row per customer (must return 0 rows).
SELECT customer_id, COUNT(*) AS current_rows
FROM dim_customer
WHERE is_current = TRUE
GROUP BY customer_id
HAVING COUNT(*) > 1;

-- 5) Reject summary by rule for the daily quality report.
SELECT rule_id, COUNT(*) AS rejected
FROM stg_reject
WHERE load_date = DATE '${load_date}'
GROUP BY rule_id
ORDER BY rejected DESC;
