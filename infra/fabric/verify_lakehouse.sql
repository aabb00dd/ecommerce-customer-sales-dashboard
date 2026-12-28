-- Run at the Fabric Lakehouse SQL analytics endpoint after the notebook and SQL sync finish.
-- Compare table counts against the Gold release manifest before using the report.
SELECT release_id, batch_date, published_at
FROM dbo.olist_release;

SELECT 'dim_date' AS table_name, COUNT_BIG(*) AS row_count FROM dbo.dim_date
UNION ALL SELECT 'dim_customers', COUNT_BIG(*) FROM dbo.dim_customers
UNION ALL SELECT 'dim_location', COUNT_BIG(*) FROM dbo.dim_location
UNION ALL SELECT 'dim_products', COUNT_BIG(*) FROM dbo.dim_products
UNION ALL SELECT 'dim_sellers', COUNT_BIG(*) FROM dbo.dim_sellers
UNION ALL SELECT 'fact_orders', COUNT_BIG(*) FROM dbo.fact_orders
UNION ALL SELECT 'fact_order_items', COUNT_BIG(*) FROM dbo.fact_order_items
UNION ALL SELECT 'fact_payments', COUNT_BIG(*) FROM dbo.fact_payments
UNION ALL SELECT 'fact_reviews', COUNT_BIG(*) FROM dbo.fact_reviews
UNION ALL SELECT 'kpi_reconciliation', COUNT_BIG(*) FROM dbo.kpi_reconciliation;

SELECT
    orders,
    delivered_orders,
    delivered_items,
    CAST(delivered_revenue AS decimal(18, 2)) AS delivered_revenue_brl,
    CAST(delivered_revenue / NULLIF(delivered_orders_with_items, 0) AS decimal(18, 2)) AS average_order_value_brl,
    CAST(100.0 * on_time_orders / NULLIF(timeliness_eligible, 0) AS decimal(8, 4)) AS on_time_delivery_pct,
    timeliness_eligible,
    average_delivery_days,
    average_order_review
FROM dbo.kpi_reconciliation;
