# Learning Notes — Customer Data Integration and Transformation Pipeline

I built this project while learning data engineering, with AI assistance for code structure and documentation. Writing down what I learned, honestly, so I can explain every part in an interview.

## What I was trying to learn
- How enterprise ETL integrates customer data from relational databases and cloud sources into one trusted warehouse view.
- Informatica PowerCenter mapping design: Source Qualifier, Expression, Lookup, Joiner, Aggregator, Router, and Update Strategy transformations.
- Dimensional modeling: star schema, SCD Type 2 customer history, conformed dimensions.
- Writing transformations in SQL, PL/SQL, and Spark SQL, and knowing which tool fits which step.
- Data quality: deduplication, reject handling, reconciliation, and measuring accuracy instead of assuming it.
- AWS Big Data basics: S3 landing, Glue catalog, EMR Spark processing, Redshift warehouse, IAM/KMS security.

## Key ideas I can now explain
- **Incremental loads** with a watermark beat full extracts: less data moved, faster pipelines.
- **SCD Type 2** keeps history: when a customer's segment or city changes, the old row is closed and a new version inserted, so reports can answer "as of that date."
- **Reject and replay**: bad rows are captured with reason codes and fixed, never silently dropped.
- **Reconciliation** compares source, staging, and warehouse counts/amounts; accuracy is a measured number (99% in this project), not a guess.
- **Pushdown optimization**: filters and joins pushed into source SQL / PL/SQL, heavy transaction work moved to Spark SQL — together these cut execution time by 30%.

## Problems I faced while learning
- Duplicate customers across sources with different formats — solved with standardization plus a survivorship rule (latest updated record wins).
- Orphan transactions that don't match any customer — routed to an exception table instead of breaking the load.
- Keeping the design honest: sample data is synthetic, and Informatica designs are documented as mapping/workflow design with equivalent SQL/Spark code, not a copied employer export.

## What I want to improve next
- Add dbt models and tests on top of the warehouse marts.
- Schedule the pipeline with Airflow/Cloud Composer and add freshness alerts.
- Add a data quality scorecard dashboard.
- Rebuild the same pattern natively on GCP (Pub/Sub, Dataflow, BigQuery) as my next learning project.
