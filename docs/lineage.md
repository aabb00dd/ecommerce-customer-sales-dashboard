# dbt lineage

Generated from the dbt manifest with product history enabled. Solid edges are dbt dependencies. Dotted edges show the Gold publication boundary.

```mermaid
flowchart LR
    n0["dim_customers"]
    n1["dim_date"]
    n2["dim_location"]
    n3["dim_products"]
    n4["dim_sellers"]
    n5["dq_relationships"]
    n6["fact_item_product_asof"]
    n7["fact_order_items"]
    n8["fact_orders"]
    n9["fact_payments"]
    n10["fact_reviews"]
    n11["kpi_reconciliation"]
    n12["stg_order_items"]
    n13["stg_orders"]
    n14["product_history"]
    n15["published_gold.dim_products"]
    n16["published_gold.fact_order_items"]
    n17["published_gold.fact_orders"]
    n18["silver.category_translation"]
    n19["silver.customers"]
    n20["silver.geolocation"]
    n21["silver.order_items"]
    n22["silver.order_payments"]
    n23["silver.order_reviews"]
    n24["silver.orders"]
    n25["silver.products"]
    n26["silver.sellers"]
    n13 --> n0
    n19 --> n0
    n13 --> n1
    n19 --> n2
    n20 --> n2
    n26 --> n2
    n18 --> n3
    n25 --> n3
    n26 --> n4
    n13 --> n5
    n19 --> n5
    n21 --> n5
    n22 --> n5
    n23 --> n5
    n24 --> n5
    n25 --> n5
    n26 --> n5
    n14 --> n6
    n16 --> n6
    n17 --> n6
    n8 --> n7
    n12 --> n7
    n12 --> n8
    n13 --> n8
    n19 --> n8
    n23 --> n8
    n8 --> n9
    n22 --> n9
    n8 --> n10
    n23 --> n10
    n7 --> n11
    n8 --> n11
    n9 --> n11
    n10 --> n11
    n13 --> n12
    n21 --> n12
    n25 --> n12
    n26 --> n12
    n19 --> n13
    n24 --> n13
    n15 --> n14
    n3 -. atomic publication .-> n15
    n7 -. atomic publication .-> n16
    n8 -. atomic publication .-> n17
```

[Data dictionary](data-dictionary.md) · [Data governance](governance.md)
