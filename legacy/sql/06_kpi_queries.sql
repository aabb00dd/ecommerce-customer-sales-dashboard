-- ============================================================
-- 06_kpi_queries.sql
-- Core KPI queries for the Olist E-Commerce Dashboard
-- Source view: dashboard_order_items
-- ============================================================


-- 1. Total revenue, total orders, total items
SELECT
    ROUND(SUM(item_revenue), 2) AS total_revenue,
    COUNT(DISTINCT order_id) AS total_orders,
    COUNT(*) AS total_order_items
FROM dashboard_order_items;


-- 2. Average order value
WITH order_totals AS (
    SELECT
        order_id,
        SUM(item_revenue) AS order_revenue
    FROM dashboard_order_items
    GROUP BY order_id
)
SELECT
    ROUND(AVG(order_revenue), 2) AS average_order_value
FROM order_totals;


-- 3. Average review score
WITH order_reviews_unique AS (
    SELECT
        order_id,
        MAX(review_score) AS review_score
    FROM dashboard_order_items
    WHERE review_score IS NOT NULL
    GROUP BY order_id
)
SELECT
    ROUND(AVG(review_score), 2) AS average_review_score
FROM order_reviews_unique;


-- 4. Average delivery time
WITH order_delivery_unique AS (
    SELECT
        order_id,
        MAX(delivery_days) AS delivery_days
    FROM dashboard_order_items
    WHERE delivery_days IS NOT NULL
    GROUP BY order_id
)
SELECT
    ROUND(AVG(delivery_days), 2) AS average_delivery_days
FROM order_delivery_unique;


-- 5. On-time delivery rate
WITH order_delivery_unique AS (
    SELECT
        order_id,
        MAX(delivered_on_time) AS delivered_on_time
    FROM dashboard_order_items
    WHERE delivered_on_time IS NOT NULL
    GROUP BY order_id
)
SELECT
    ROUND(100.0 * SUM(delivered_on_time) / COUNT(*), 2) AS on_time_delivery_rate_percent
FROM order_delivery_unique;


-- 6. Monthly revenue and orders
SELECT
    strftime('%Y-%m', order_purchase_timestamp) AS order_month,
    ROUND(SUM(item_revenue), 2) AS revenue,
    COUNT(DISTINCT order_id) AS orders,
    COUNT(*) AS order_items
FROM dashboard_order_items
GROUP BY order_month
ORDER BY order_month;


-- 7. Top 10 product categories by revenue
SELECT
    product_category,
    ROUND(SUM(item_revenue), 2) AS revenue,
    COUNT(DISTINCT order_id) AS orders,
    COUNT(*) AS order_items
FROM dashboard_order_items
GROUP BY product_category
ORDER BY revenue DESC
LIMIT 10;


-- 8. Revenue by customer state
SELECT
    customer_state,
    ROUND(SUM(item_revenue), 2) AS revenue,
    COUNT(DISTINCT order_id) AS orders,
    ROUND(SUM(item_revenue) / COUNT(DISTINCT order_id), 2) AS average_order_value
FROM dashboard_order_items
GROUP BY customer_state
ORDER BY revenue DESC;


-- 9. Review score distribution
WITH order_reviews_unique AS (
    SELECT
        order_id,
        MAX(review_score) AS review_score
    FROM dashboard_order_items
    WHERE review_score IS NOT NULL
    GROUP BY order_id
)
SELECT
    review_score,
    COUNT(*) AS orders
FROM order_reviews_unique
GROUP BY review_score
ORDER BY review_score;


-- 10. Payment type summary
SELECT
    payment_types,
    COUNT(DISTINCT order_id) AS orders,
    ROUND(SUM(item_revenue), 2) AS revenue
FROM dashboard_order_items
GROUP BY payment_types
ORDER BY orders DESC;


-- 11. Top 10 sellers by revenue
SELECT
    seller_id,
    seller_city,
    seller_state,
    ROUND(SUM(item_revenue), 2) AS revenue,
    COUNT(DISTINCT order_id) AS orders,
    COUNT(*) AS order_items
FROM dashboard_order_items
GROUP BY seller_id, seller_city, seller_state
ORDER BY revenue DESC
LIMIT 10;