# Architecture and data contracts

```mermaid
flowchart LR
    Source["Nine original Olist CSVs"] --> Land["Python landing and SHA-256 manifest"]
    Source --> Replay["Historical replay inbox"]
    Source -. simulated order events .-> Kafka["Kafka / optional historical replay"]
    Kafka --> Stream["Spark checkpoints, Bronze offsets, Silver deduplication"]
    Stream --> Simulated["Simulated Gold daily activity"]
    Stream --> DLQ["Dead-letter outbox and Kafka topic"]
    Replay --> Airflow["Airflow daily schedule and retries"]
    Airflow --> Land
    Land --> Bronze["Bronze Parquet, one immutable folder per batch"]
    Bronze --> Spark["PySpark normalization and row validation"]
    Spark --> Silver["Silver Parquet, typed records and issue flags"]
    Silver --> Merge["PostgreSQL COPY and keyed upserts"]
    Flexible["Azure Database for PostgreSQL Flexible Server"] -. managed database profile .-> Merge
    Merge --> State["Silver current-state tables"]
    Merge --> Ops["Batch history, checkpoints and rejected rows"]
    State --> DBT["dbt candidate schema, models and tests"]
    DBT --> Gold["Gold tested dimensional tables"]
    DBT --> Ops
    Gold --> BI["Power BI semantic model and report pages"]
    Gold -. category observations .-> History["dbt product snapshot and point-in-time item table"]
    Gold --> Export["Consistent Gold Parquet export"]
    Bronze -. archive .-> ADLS["Azure ADLS Gen2"]
    Silver -. archive .-> ADLS
    Export --> ADLS
    ADLS -. shortcut and notebook .-> Fabric["Microsoft Fabric Delta Lakehouse"]
    Fabric -. SQL analytics endpoint .-> BI
```

The managed database profile keeps the PostgreSQL data contract and changes the hosting and connection configuration. The checked-in Fabric path reads a versioned Gold Parquet export from ADLS Gen2, checks the release manifest and table counts, and writes Delta tables. The dotted links show deployment options. [Cloud reproduction](azure-fabric.md) · [Managed cloud deployment record](managed-cloud-results.md)

Kafka reuses the Olist order key and lands its messages in the independent `olist_stream` medallion tables. The optional product snapshot acquires the batch publication lock and writes a separate history table so a later Gold publication remains independent. [Streaming contract](streaming.md) · [Product history](product-history.md) · [Governance](governance.md) · [Generated dbt lineage](lineage.md)

```mermaid
erDiagram
    DIM_DATE ||--o{ FACT_ORDERS : order_date
    DIM_DATE ||--o{ FACT_ORDER_ITEMS : order_date
    DIM_DATE ||--o{ FACT_PAYMENTS : order_date
    DIM_DATE ||--o{ FACT_REVIEWS : order_date
    DIM_CUSTOMERS ||--o{ FACT_ORDERS : customer_key
    DIM_CUSTOMERS ||--o{ FACT_ORDER_ITEMS : customer_key
    DIM_CUSTOMERS ||--o{ FACT_PAYMENTS : customer_key
    DIM_CUSTOMERS ||--o{ FACT_REVIEWS : customer_key
    DIM_LOCATION ||--o{ FACT_ORDERS : customer_location
    DIM_LOCATION ||--o{ FACT_ORDER_ITEMS : customer_location
    DIM_LOCATION ||--o{ FACT_PAYMENTS : customer_location
    DIM_LOCATION ||--o{ FACT_REVIEWS : customer_location
    DIM_PRODUCTS ||--o{ FACT_ORDER_ITEMS : product_key
    DIM_SELLERS ||--o{ FACT_ORDER_ITEMS : seller_key
    FACT_ORDERS ||..o{ FACT_ORDER_ITEMS : order_id
    FACT_ORDERS ||..o{ FACT_PAYMENTS : order_id
    FACT_ORDERS ||..o{ FACT_REVIEWS : order_id
```

| Table | Grain and primary key | Foreign keys and notes |
|---|---|---|
| `dim_customers` | One Olist order-customer identity. `customer_key` | Use `customer_unique_id` for a recurring buyer. Several customer keys can share one buyer ID. Segments use delivered order frequency. |
| `dim_products` | One product. `product_key` | Prefer the English category mapping, then the source label, then `unknown`. |
| `dim_sellers` | One seller. `seller_key` | `location_key` references the seller location. Seller city and state are denormalized for explicit seller visuals. |
| `dim_location` | One observed zip prefix, normalized city and state. `location_key` | Surrogate hash of the three attributes. Coordinates are means of distinct, valid observations for the same geographic key. Missing coordinates remain null. |
| `dim_date` | One calendar day. `date_day` | Contiguous across complete purchase calendar years. |
| `fact_orders` | One order across eligible customer links and all statuses. `order_id` | Date, customer, customer location. Item totals roll up first. Review average uses values per order. |
| `fact_order_items` | One item sequence per order. `order_id, order_item_id` | Order, date, customer, customer location, product and seller. Item value is price plus freight, in BRL. |
| `fact_payments` | One payment sequence per order. `order_id, payment_sequential` | Order, date, customer and customer location. Monetary value is the payment record amount. |
| `fact_reviews` | One response ID per order. `order_id, review_id` | Order, date, customer and customer location. Individual scores support a response histogram. |
| `dq_relationships` | One missing parent link per typed child and parent type | Pending rows stay in Silver. Several missing links may refer to a single child. |
| `kpi_reconciliation` | One metrics row per published release | Source-to-target audit totals, including the timeliness denominator. |

Primary grains are enforced by PostgreSQL unique indexes and dbt tests. dbt validates logical relationships with tests. The dotted edges denote covered lineage checks and should stay inactive in the Power BI model. Active Power BI edges connect conformed dimensions directly to facts. Customer geography and seller geography are separate analytical roles.

## Batch and quality semantics

- Bronze retains every original column as text, including blank values, plus source filename, row number, ingest timestamp and logical batch date. SHA-256 fingerprints cover source file bytes. A repeated date with different content fails. Invalid file shape fails the batch before publication.
- PySpark parses types, standardizes Brazilian states, zip prefixes, coordinates, city and categories, checks core keys, scores and decimal values, and flags optional invalid timestamps. For a duplicated natural key inside a file, the last valid source record wins. Travel duration and timeliness exclude chronologically invalid or missing timestamps. Source timestamps are interpreted as unzoned historical merchant times.
- PostgreSQL buffers each typed table with COPY and merges it transactionally. A later logical batch date wins key conflicts. Earlier backfills can fill missing keys. Bronze and Silver manifests are immutable local directories. Upserts provide mutable current-state Silver. Olist has no reliable upstream change feed or delete markers.
- The highest published logical date is the watermark. An unseen batch within seven days can arrive out of sequence. Older dates require `--backfill`. Ready folders are processed in order and on a checkpoint retry. The replay labels dates by purchase, review answer date, and a deterministic three-day delay for some item and payment rows. It replays available snapshot values, including final order statuses.
- Syntactically valid children with missing parents are kept in Silver and excluded from Gold until the relationship resolves. Invalid rows and per-field warnings are recorded with Bronze locators in `pipeline_ops.record_issue`. A quality summary tracks input, valid, rejected, duplicate, existing and applied row counts per table. It also tracks delivered orders without usable timestamps and orders where payment and item totals differ by more than R$0.01. Volume warnings compare orders, items, payments and reviews with the previous 14 eligible batches after at least three observations. Counts below 40% or above 250% of the median flag review.
- Gold is rebuilt at Olist scale using indexed, dbt-tested tables. A session advisory lock serializes writers. The Silver transaction and checkpoint commit together. dbt builds privately in `gold_build`. After the tests pass, PostgreSQL publishes Gold and advances the watermark in one transaction. If a batch fails after Silver commits, repeat its input batch to rebuild Gold from the checkpoint. Existing Gold remains readable until publication.
- `pipeline_ops.attempt` records attempts and stages. Configure a webhook for failures or quality warnings involving volume or unresolved links. Structured logs contain batch IDs and aggregate counts. Maintain raw review text access separately from BI readers.
