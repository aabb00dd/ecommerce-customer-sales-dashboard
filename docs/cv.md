# Olist portfolio copy

## CV

- Built an incremental PySpark, PostgreSQL and dbt pipeline for 99,441 Olist orders, reconciling R$15.42 million in delivered revenue and delivering a four-page Power BI report.
- Provisioned a temporary Azure VM and ADLS Gen2 with Bicep, verified ten Gold Parquet tables and passed 73 dbt data tests per batch.
- Deployed Olist using Azure Database for PostgreSQL Flexible Server and executed pipelines and SQL queries in Microsoft Fabric.
- Implemented simulated Kafka replay through Spark Structured Streaming with Kafka offset checkpoints, PostgreSQL event deduplication, and a durable dead-letter outbox.
- Built dbt SCD Type 2 product snapshots and point-in-time joins, and generated a classified data dictionary and lineage graph from the dbt manifest.
- Reduced the measured seller-month PostgreSQL query median by 85.8% with a partial covering index. Analyzed buyer retention and the association between late delivery and reviews using confidence intervals and buyer-clustered regression.

## LinkedIn

I turned an Olist SQLite and Excel analysis into an incremental data platform with PySpark, PostgreSQL, dbt and Power BI. The verified Azure VM run reconciled 99,441 orders and R$15.42 million in delivered revenue, then published ten Gold Parquet tables to ADLS Gen2. I added a simulated Kafka stream, dbt product history, an indexed seller report query and a reproducible analysis of customer retention, delivery reliability and reviews. I also deployed Olist with Azure Database for PostgreSQL Flexible Server and ran Microsoft Fabric pipelines and SQL queries.

[Azure VM evidence](azure-demo-results.md) · [Managed cloud deployment record](managed-cloud-results.md) · [Current business insights](business-insights.md) · [Portfolio case study](https://abdalrahman-mohammed.vercel.app/projects/ecommerce-analytics/)
