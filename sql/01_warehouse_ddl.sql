-- Customer Data Integration and Transformation Pipeline
-- Warehouse DDL: staging, star-schema dimensions (SCD2), fact, audit.
-- Dialect: standard SQL / Amazon Redshift friendly.

-- ---------------------------------------------------------------- staging
CREATE TABLE IF NOT EXISTS stg_customer (
    customer_id   VARCHAR(64)  NOT NULL,
    full_name     VARCHAR(200),
    email         VARCHAR(200),
    segment       VARCHAR(50),
    city          VARCHAR(100),
    state         VARCHAR(50),
    status        VARCHAR(30),
    source_system VARCHAR(50),
    updated_at    TIMESTAMP,
    load_date     DATE         NOT NULL
);

CREATE TABLE IF NOT EXISTS stg_transaction (
    transaction_id   VARCHAR(64) NOT NULL,
    customer_id      VARCHAR(64) NOT NULL,
    product_id       VARCHAR(64) NOT NULL,
    transaction_date DATE        NOT NULL,
    amount           DECIMAL(14,2),
    quantity         INTEGER,
    channel          VARCHAR(30),
    status           VARCHAR(30),
    load_date        DATE        NOT NULL
);

CREATE TABLE IF NOT EXISTS stg_reject (
    source_table  VARCHAR(50),
    record_key    VARCHAR(64),
    rule_id       VARCHAR(10),
    reason        VARCHAR(500),
    load_date     DATE NOT NULL
);

-- ------------------------------------------------------------- dimensions
-- SCD Type 2: one current row per customer, full attribute history.
CREATE TABLE IF NOT EXISTS dim_customer (
    customer_key   BIGINT IDENTITY(1,1) PRIMARY KEY,
    customer_id    VARCHAR(64)  NOT NULL,          -- natural key
    full_name      VARCHAR(200),
    email          VARCHAR(200),
    segment        VARCHAR(50),
    city           VARCHAR(100),
    state          VARCHAR(50),
    status         VARCHAR(30),
    effective_from DATE         NOT NULL,
    effective_to   DATE         NOT NULL DEFAULT DATE '9999-12-31',
    is_current     BOOLEAN      NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS dim_product (
    product_key  BIGINT IDENTITY(1,1) PRIMARY KEY,
    product_id   VARCHAR(64) NOT NULL,
    product_name VARCHAR(200),
    category     VARCHAR(100),
    brand        VARCHAR(100)
);

CREATE TABLE IF NOT EXISTS dim_date (
    date_key      INTEGER PRIMARY KEY,             -- YYYYMMDD
    calendar_date DATE    NOT NULL,
    year          INTEGER NOT NULL,
    quarter       INTEGER NOT NULL,
    month         INTEGER NOT NULL,
    month_name    VARCHAR(20),
    day_of_week   VARCHAR(20),
    is_weekend    BOOLEAN
);

-- ------------------------------------------------------------------- fact
-- Grain: one row per transaction. Partitioned/sorted for date + customer reporting.
CREATE TABLE IF NOT EXISTS fact_customer_transactions (
    transaction_key BIGINT IDENTITY(1,1) PRIMARY KEY,
    transaction_id  VARCHAR(64)   NOT NULL,
    customer_key    BIGINT        NOT NULL REFERENCES dim_customer (customer_key),
    product_key     BIGINT        NOT NULL REFERENCES dim_product (product_key),
    date_key        INTEGER       NOT NULL REFERENCES dim_date (date_key),
    amount          DECIMAL(14,2) NOT NULL,
    quantity        INTEGER       NOT NULL,
    channel         VARCHAR(30),
    status          VARCHAR(30),
    load_date       DATE          NOT NULL
)
DISTKEY (customer_key)
SORTKEY (date_key, customer_key, product_key);

-- ------------------------------------------------------------------ audit
CREATE TABLE IF NOT EXISTS load_audit (
    load_date         DATE PRIMARY KEY,
    source_customers  BIGINT,
    source_transactions BIGINT,
    loaded_customers  BIGINT,
    loaded_transactions BIGINT,
    rejected_records  BIGINT,
    accuracy_pct      DECIMAL(6,3),
    started_at        TIMESTAMP,
    finished_at       TIMESTAMP,
    status            VARCHAR(20)
);
