# Customer Data Integration and Transformation Pipeline

An enterprise ETL platform that integrates customer and transaction data from relational databases and cloud-based sources into a governed data warehouse — built with Informatica PowerCenter, SQL, PL/SQL, and Spark SQL, and integrated with AWS Big Data services for secure, scalable storage and processing.

> **Portfolio note:** This repository presents the design and implementation patterns from my own project work, rebuilt with synthetic sample data. Informatica mapping/workflow designs are documented in `docs/`, with equivalent SQL, PL/SQL, and Spark SQL code in `sql/` and `src/`. It contains no employer code and no employer data.

## Results at a glance

| Metric | Result |
|---|---|
| Transaction volume processed | **2M+ transactions daily** |
| Data accuracy achieved | **99%** |
| Pipeline execution time | **Reduced by 30%** through data-model and transformation optimization |
| Sources integrated | Relational databases + cloud-based sources |
| Target | Enterprise data warehouse with scalable reporting marts |

## Business problem

Customer data lived in multiple systems — relational databases for core customer and account records, and cloud-based sources for transactions and interactions. Each source had its own formats, keys, duplicates, and quality issues, so reporting teams could not get one trusted, consistent view of the customer.

The project built a single integration and transformation pipeline that:

- Extracts customer and transaction data from relational and cloud sources on a daily schedule.
- Standardizes, deduplicates, and validates records before they reach the warehouse.
- Models the data as a star schema so reporting scales as volume grows.
- Runs heavy transformations with SQL, PL/SQL, and Spark SQL over **2M+ transactions daily**.
- Lands and processes data securely on AWS Big Data services.
- Proves quality with reconciliation and accuracy checks — **99% data accuracy**.

## My role and contributions

- **Built and managed the ETL pipelines in Informatica PowerCenter**, ensuring seamless integration of data from relational databases and cloud-based sources into the data warehouse.
- **Designed and optimized the data model and transformation workflows** to support scalable reporting, **reducing pipeline execution time by 30%**.
- **Wrote SQL, PL/SQL, and Spark SQL transformations** processing **2M+ transactions daily** at **99% data accuracy** — including customer deduplication, slowly changing dimension (SCD Type 2) history, and transaction conformance.
- **Integrated the ETL pipelines with AWS Big Data services** (S3, Glue, EMR, Redshift) for secure, efficient storage and processing.
- **Coordinated data quality checks** to identify and resolve inconsistencies, bringing the data in line with organization standards before it reached reporting.

## Architecture

```mermaid
flowchart LR
    subgraph Sources
        RDB[(Relational databases<br/>customer · account · product)]
        CLOUD[(Cloud-based sources<br/>transactions · interactions)]
    end

    subgraph ETL["Informatica PowerCenter ETL"]
        SQ[Source Qualifier<br/>extract + filter]
        EXP[Expression<br/>standardize · cleanse]
        LKP[Lookup<br/>reference + existing dims]
        JNR[Joiner<br/>customer + transaction]
        AGG[Aggregator<br/>daily rollups]
        RTR[Router<br/>valid / reject]
        UPD[Update Strategy<br/>insert · update · SCD2]
        SQ --> EXP --> LKP --> JNR --> AGG --> RTR --> UPD
    end

    RDB --> SQ
    CLOUD --> SQ
    RTR -->|rejected rows| REJ[(Reject / error files<br/>review + replay)]

    subgraph AWS["AWS Big Data"]
        S3[(Amazon S3<br/>landing + archive)]
        GLUE[AWS Glue<br/>catalog + jobs]
        EMR[Amazon EMR<br/>Spark SQL processing]
        S3 --> GLUE --> EMR
    end

    UPD --> STG[(Staging area<br/>conformed records)]
    STG --> S3
    EMR -->|SQL · PL/SQL · Spark SQL<br/>transformations| DW

    subgraph Warehouse["Data warehouse"]
        DW[(Star schema<br/>dim_customer SCD2 · dim_product<br/>dim_date · fact_customer_transactions)]
        MARTS[Reporting marts<br/>customer 360 · sales · quality]
        DW --> MARTS
    end

    MARTS --> BI[BI / reporting<br/>scalable dashboards]
    DQ[Data quality + reconciliation<br/>99% accuracy checks] -.validates.-> STG
    DQ -.validates.-> DW
```

## Step-by-step data flow

1. **Extract** — Informatica PowerCenter sessions pull incremental customer, account, and product data from relational databases, and daily transaction files/feeds from cloud-based sources. Source Qualifier transformations filter to changed records only (watermark-based incremental load).
2. **Standardize and cleanse** — Expression transformations trim and case-normalize names and emails, standardize dates and currency, derive flags, and apply default values for missing attributes.
3. **Enrich and conform** — Lookup transformations resolve reference data and existing dimension keys; Joiner transformations bring customer and transaction streams together on conformed keys.
4. **Validate and route** — Router transformations send valid records forward and rejected rows (missing keys, invalid amounts, broken references) to reject files for review and replay — nothing is silently dropped.
5. **Stage** — Conformed records land in staging tables and in Amazon S3 (partitioned by load date), giving a replayable, auditable copy of every load.
6. **Transform at scale** — SQL and PL/SQL procedures merge customers into the SCD Type 2 dimension; Spark SQL jobs on EMR (cataloged by AWS Glue) process the 2M+ daily transactions — deduplication, conformance to dimension keys, and daily aggregation.
7. **Load the warehouse** — Update Strategy logic inserts new dimension versions, closes changed ones, and loads `fact_customer_transactions` at transaction grain.
8. **Check quality** — Reconciliation queries compare source vs. staging vs. warehouse counts and amounts; accuracy is calculated and reported per load (**99% data accuracy**).
9. **Serve reporting** — Reporting marts and BI dashboards read the star schema, so queries stay fast and consistent as volume grows.

## Tech stack

| Layer | Technologies |
|---|---|
| ETL / integration | Informatica PowerCenter (mappings, workflows, sessions, scheduling) |
| Transformation | SQL · PL/SQL · Spark SQL · PySpark |
| Cloud / Big Data | AWS S3 · AWS Glue · Amazon EMR · Amazon Redshift |
| Data modeling | Dimensional modeling · star schema · SCD Type 2 |
| Data quality | Validation rules · reject handling · reconciliation · accuracy reporting |
| Security | IAM roles · KMS encryption · data masking · audit logging |
| Languages | SQL · PL/SQL · Python |

## Data model

Star schema designed for scalable reporting (full detail in [`docs/data_model.md`](docs/data_model.md)):

```mermaid
erDiagram
    DIM_CUSTOMER ||--o{ FACT_CUSTOMER_TRANSACTIONS : "customer_key"
    DIM_PRODUCT  ||--o{ FACT_CUSTOMER_TRANSACTIONS : "product_key"
    DIM_DATE     ||--o{ FACT_CUSTOMER_TRANSACTIONS : "date_key"

    DIM_CUSTOMER {
        bigint customer_key PK
        string customer_id "natural key"
        string full_name
        string email
        string segment
        string city
        string state
        date effective_from
        date effective_to
        boolean is_current
    }
    DIM_PRODUCT {
        bigint product_key PK
        string product_id "natural key"
        string product_name
        string category
    }
    DIM_DATE {
        int date_key PK
        date calendar_date
        int year
        int month
        string month_name
        boolean is_weekend
    }
    FACT_CUSTOMER_TRANSACTIONS {
        bigint transaction_key PK
        bigint customer_key FK
        bigint product_key FK
        int date_key FK
        string transaction_id
        decimal amount
        int quantity
        string channel
        string status
    }
```

- **`dim_customer` (SCD Type 2)** — full history of customer attribute changes (segment, city, status) with `effective_from` / `effective_to` / `is_current`, so reports can answer both "as of today" and "as of that date".
- **`dim_product`, `dim_date`** — conformed dimensions shared by every mart.
- **`fact_customer_transactions`** — one row per transaction, partitioned by date, with amount/quantity measures for customer, product, and channel reporting.

## Key transformations

- **Customer standardization** — name/email normalization, duplicate detection on natural key + email, survivorship rule: latest updated record wins.
- **SCD Type 2 merge** — PL/SQL procedure and equivalent Spark logic compare incoming attributes with the current dimension row; changed customers get a new version, unchanged customers are untouched.
- **Transaction conformance** — Spark SQL joins 2M+ daily transactions to dimension surrogate keys, rejects orphan transactions to an exception table, and aggregates daily customer totals.
- **Incremental loading** — watermark/high-water-mark extraction so each run processes only new and changed records.
- **Reject and replay** — every rejected row is captured with a reason code, fixed at source or in mapping logic, and replayed without re-running the full load.

## Performance optimization — 30% faster execution

- Replaced full-table extracts with **incremental, watermark-based loads**.
- Pushed filters and joins into **Source Qualifier SQL overrides** and database-side PL/SQL instead of moving raw rows through the ETL engine.
- Moved the heaviest transaction transformations to **Spark SQL on EMR**, partitioned by transaction date.
- Tuned the warehouse model: **partitioning by date, clustering/sort keys on customer and product**, and aggregate marts for the most common reports.
- Parallelized independent Informatica sessions in the workflow and right-sized session buffer/cache settings for Lookup and Joiner transformations.

Together these changes **reduced pipeline execution time by 30%** while volume kept growing.

## Data quality framework — 99% accuracy

Rules are documented in [`docs/data_quality_rules.md`](docs/data_quality_rules.md) and implemented in `src/data_quality.py` and `sql/04_reconciliation_accuracy.sql`:

- **Completeness** — required keys and attributes present; row-count reconciliation source → staging → warehouse.
- **Validity** — email format, positive amounts, valid status/channel values, dates within range.
- **Uniqueness** — no duplicate customer natural keys in the current dimension; no duplicate transaction IDs in the fact.
- **Consistency** — every fact row resolves to a customer, product, and date dimension row (no orphans).
- **Accuracy** — per-load accuracy = valid, reconciled records ÷ total records, reported daily; the pipeline sustained **99% data accuracy** over 2M+ daily transactions.
- **Issue resolution** — inconsistencies are logged with reason codes, coordinated with source owners, fixed, and replayed until the data meets organization standards.

## Security

- **IAM** least-privilege roles for ETL, Glue, and EMR jobs; no embedded credentials.
- **Encryption** — S3 server-side encryption with KMS, encrypted warehouse storage, TLS in transit.
- **Masking** — sensitive customer fields (email, phone) masked in lower environments and reporting views.
- **Audit** — load audit table records every run: source counts, rejected counts, accuracy, start/end times, and operator.

## Repository structure

```text
customer-data-integration-pipeline/
 ├── README.md                  This file
 ├── docs/
 │    ├── informatica_mapping_design.md   Mapping/workflow design
 │    ├── data_model.md                   Star schema + SCD2 design
 │    ├── data_quality_rules.md           DQ rules + accuracy method
 │    └── runbook.md                      Operations, scheduling, recovery
 ├── sql/
 │    ├── 01_warehouse_ddl.sql            Staging, dimensions, fact
 │    ├── 02_plsql_customer_merge.sql     PL/SQL SCD2 merge + DQ package
 │    ├── 03_transformations.sql          Transformation SQL / Spark SQL
 │    └── 04_reconciliation_accuracy.sql  Reconciliation + accuracy queries
 ├── src/
 │    ├── customer_transform.py           Dedup, SCD2, Spark SQL job
 │    ├── data_quality.py                 DQ rules + accuracy calculation
 │    └── generate_synthetic_data.py      Synthetic customers/transactions
 ├── sample_data/               Small synthetic CSVs for the demo
 └── tests/                     Unit tests (stdlib unittest, no cloud deps)
```

## How to run the demo

No cloud account needed — the core logic runs locally on synthetic data:

```bash
# 1. Generate synthetic customers + transactions
python src/generate_synthetic_data.py --customers 200 --transactions 2000

# 2. Run the transformation demo (dedup, SCD2 merge, DQ, accuracy report)
python src/customer_transform.py --demo

# 3. Run the unit tests
PYTHONPATH=src:. python -m unittest discover -s tests -v
```

For the warehouse side, apply `sql/01_warehouse_ddl.sql`, then `sql/02_plsql_customer_merge.sql` (Oracle-style PL/SQL) or the Spark SQL equivalents in `sql/03_transformations.sql` on EMR/Glue, and verify each load with `sql/04_reconciliation_accuracy.sql`.

## What this demonstrates

- Enterprise ETL design with **Informatica PowerCenter** — mappings, transformations, workflows, sessions, scheduling, and reject handling.
- **Data modeling** for scalable reporting: star schema, conformed dimensions, SCD Type 2 history.
- High-volume transformation with **SQL, PL/SQL, and Spark SQL** — 2M+ transactions daily.
- **AWS Big Data integration** — S3 landing, Glue catalog, EMR processing, Redshift warehouse.
- Measurable engineering results: **30% faster pipeline execution** and **99% data accuracy** through optimization and a real data quality framework.

## Author

**Priyanka Valluri** — Data Engineer | Data Analyst
[LinkedIn](https://www.linkedin.com/in/vpriyanka14/)
