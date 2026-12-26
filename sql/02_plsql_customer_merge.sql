-- PL/SQL package: customer SCD Type 2 merge + data quality checks.
-- Oracle-style PL/SQL equivalent of the Informatica dimension load.
-- Tracked attributes: full_name, email, segment, city, state, status.

CREATE OR REPLACE PACKAGE pkg_customer_dw AS
    PROCEDURE merge_dim_customer (p_load_date IN DATE);
    PROCEDURE run_dq_checks      (p_load_date IN DATE);
    FUNCTION  accuracy_pct       (p_load_date IN DATE) RETURN NUMBER;
END pkg_customer_dw;
/

CREATE OR REPLACE PACKAGE BODY pkg_customer_dw AS

    PROCEDURE merge_dim_customer (p_load_date IN DATE) IS
    BEGIN
        -- 1) Close current rows whose tracked attributes changed.
        UPDATE dim_customer d
           SET d.effective_to = p_load_date - 1,
               d.is_current   = 0
         WHERE d.is_current = 1
           AND EXISTS (
                SELECT 1
                  FROM stg_customer s
                 WHERE s.customer_id = d.customer_id
                   AND s.load_date   = p_load_date
                   AND (   NVL(s.full_name, '#') <> NVL(d.full_name, '#')
                        OR NVL(s.email,     '#') <> NVL(d.email,     '#')
                        OR NVL(s.segment,   '#') <> NVL(d.segment,   '#')
                        OR NVL(s.city,      '#') <> NVL(d.city,      '#')
                        OR NVL(s.state,     '#') <> NVL(d.state,     '#')
                        OR NVL(s.status,    '#') <> NVL(d.status,    '#')));

        -- 2) Insert new customers and new versions of changed customers.
        INSERT INTO dim_customer (
            customer_id, full_name, email, segment, city, state, status,
            effective_from, effective_to, is_current)
        SELECT s.customer_id, s.full_name, s.email, s.segment, s.city,
               s.state, s.status, p_load_date, DATE '9999-12-31', 1
          FROM stg_customer s
         WHERE s.load_date = p_load_date
           AND NOT EXISTS (
                SELECT 1
                  FROM dim_customer d
                 WHERE d.customer_id = s.customer_id
                   AND d.is_current  = 1);

        COMMIT;
    END merge_dim_customer;

    PROCEDURE run_dq_checks (p_load_date IN DATE) IS
    BEGIN
        -- DQ-01/DQ-02: missing key or invalid email in staged customers.
        INSERT INTO stg_reject (source_table, record_key, rule_id, reason, load_date)
        SELECT 'stg_customer', customer_id, 'DQ-02',
               'Missing customer_id or invalid email', p_load_date
          FROM stg_customer
         WHERE load_date = p_load_date
           AND (customer_id IS NULL
                OR email IS NULL
                OR email NOT LIKE '%_@_%._%');

        -- DQ-03/DQ-04: invalid amount/quantity/status in staged transactions.
        INSERT INTO stg_reject (source_table, record_key, rule_id, reason, load_date)
        SELECT 'stg_transaction', transaction_id, 'DQ-03',
               'Invalid amount, quantity, or status', p_load_date
          FROM stg_transaction
         WHERE load_date = p_load_date
           AND (amount IS NULL OR amount <= 0
                OR quantity IS NULL OR quantity <= 0
                OR status NOT IN ('COMPLETED','PENDING','REFUNDED','CANCELLED'));

        -- DQ-08: orphan transactions (customer not in dimension).
        INSERT INTO stg_reject (source_table, record_key, rule_id, reason, load_date)
        SELECT 'stg_transaction', t.transaction_id, 'DQ-08',
               'Customer not found in dim_customer', p_load_date
          FROM stg_transaction t
         WHERE t.load_date = p_load_date
           AND NOT EXISTS (
                SELECT 1 FROM dim_customer d
                 WHERE d.customer_id = t.customer_id
                   AND d.is_current  = 1);

        COMMIT;
    END run_dq_checks;

    FUNCTION accuracy_pct (p_load_date IN DATE) RETURN NUMBER IS
        v_total    NUMBER;
        v_rejected NUMBER;
    BEGIN
        SELECT (SELECT COUNT(*) FROM stg_customer    WHERE load_date = p_load_date)
             + (SELECT COUNT(*) FROM stg_transaction WHERE load_date = p_load_date)
          INTO v_total FROM dual;

        SELECT COUNT(*) INTO v_rejected
          FROM stg_reject WHERE load_date = p_load_date;

        IF v_total = 0 THEN
            RETURN 100;
        END IF;
        RETURN ROUND(100 * (v_total - v_rejected) / v_total, 3);
    END accuracy_pct;

END pkg_customer_dw;
/

-- Example run:
-- BEGIN
--   pkg_customer_dw.run_dq_checks(DATE '2026-12-26');
--   pkg_customer_dw.merge_dim_customer(DATE '2026-12-26');
-- END;
-- /
