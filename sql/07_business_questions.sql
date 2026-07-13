-- ============================================================
-- 07_business_questions.sql
-- Business analysis queries for the Olist E-Commerce Dashboard
-- Source view: dashboard_order_items
-- ============================================================


-- ============================================================
-- Q1. Which product categories generate the most revenue?
-- ============================================================

SELECT
    product_category,
    ROUND(SUM(item_revenue), 2) AS revenue,
    COUNT(DISTINCT order_id) AS orders,
    COUNT(*) AS order_items,
    ROUND(SUM(item_revenue) / COUNT(DISTINCT order_id), 2) AS average_order_value
FROM dashboard_order_items
GROUP BY product_category
ORDER BY revenue DESC
LIMIT 15;


-- ============================================================
-- Q2. Which product categories have high revenue but low review scores?
-- Useful for identifying categories that sell well but may create customer satisfaction problems.
-- ============================================================

WITH category_metrics AS (
    SELECT
        product_category,
        ROUND(SUM(item_revenue), 2) AS revenue,
        COUNT(DISTINCT order_id) AS orders,
        ROUND(AVG(review_score), 2) AS avg_review_score
    FROM dashboard_order_items
    WHERE review_score IS NOT NULL
    GROUP BY product_category
    HAVING orders >= 100
)
SELECT
    product_category,
    revenue,
    orders,
    avg_review_score
FROM category_metrics
WHERE avg_review_score < 4.0
ORDER BY revenue DESC
LIMIT 15;


-- ============================================================
-- Q3. Which customer states generate the most revenue and orders?
-- ============================================================

WITH state_order_totals AS (
    SELECT
        customer_state,
        order_id,
        SUM(item_revenue) AS order_revenue
    FROM dashboard_order_items
    GROUP BY customer_state, order_id
)
SELECT
    customer_state,
    ROUND(SUM(order_revenue), 2) AS revenue,
    COUNT(order_id) AS orders,
    ROUND(AVG(order_revenue), 2) AS average_order_value
FROM state_order_totals
GROUP BY customer_state
ORDER BY revenue DESC;


-- ============================================================
-- Q4. How does revenue change over time?
-- ============================================================

WITH monthly_order_totals AS (
    SELECT
        strftime('%Y-%m', order_purchase_timestamp) AS order_month,
        order_id,
        SUM(item_revenue) AS order_revenue
    FROM dashboard_order_items
    GROUP BY order_month, order_id
)
SELECT
    order_month,
    ROUND(SUM(order_revenue), 2) AS revenue,
    COUNT(order_id) AS orders,
    ROUND(AVG(order_revenue), 2) AS average_order_value
FROM monthly_order_totals
GROUP BY order_month
ORDER BY order_month;


-- ============================================================
-- Q5. How does delivery time affect customer review score?
-- ============================================================

WITH order_delivery_reviews AS (
    SELECT
        order_id,
        MAX(delivery_days) AS delivery_days,
        MAX(review_score) AS review_score
    FROM dashboard_order_items
    WHERE delivery_days IS NOT NULL
      AND review_score IS NOT NULL
    GROUP BY order_id
)
SELECT
    CASE
        WHEN delivery_days <= 5 THEN '0-5 days'
        WHEN delivery_days <= 10 THEN '6-10 days'
        WHEN delivery_days <= 20 THEN '11-20 days'
        ELSE '20+ days'
    END AS delivery_time_group,
    COUNT(*) AS orders,
    ROUND(AVG(review_score), 2) AS avg_review_score
FROM order_delivery_reviews
GROUP BY delivery_time_group
ORDER BY
    CASE delivery_time_group
        WHEN '0-5 days' THEN 1
        WHEN '6-10 days' THEN 2
        WHEN '11-20 days' THEN 3
        ELSE 4
    END;


-- ============================================================
-- Q6. Do late deliveries receive lower review scores?
-- ============================================================

WITH order_delivery_reviews AS (
    SELECT
        order_id,
        MAX(delivered_on_time) AS delivered_on_time,
        MAX(review_score) AS review_score
    FROM dashboard_order_items
    WHERE review_score IS NOT NULL
    GROUP BY order_id
)
SELECT
    CASE
        WHEN delivered_on_time = 1 THEN 'On time'
        ELSE 'Late'
    END AS delivery_status,
    COUNT(*) AS orders,
    ROUND(AVG(review_score), 2) AS avg_review_score
FROM order_delivery_reviews
GROUP BY delivery_status;


-- ============================================================
-- Q7. Which cities generate the most orders and revenue?
-- ============================================================

WITH city_order_totals AS (
    SELECT
        customer_city,
        customer_state,
        order_id,
        SUM(item_revenue) AS order_revenue
    FROM dashboard_order_items
    GROUP BY customer_city, customer_state, order_id
)
SELECT
    customer_city,
    customer_state,
    COUNT(order_id) AS orders,
    ROUND(SUM(order_revenue), 2) AS revenue,
    ROUND(AVG(order_revenue), 2) AS average_order_value
FROM city_order_totals
GROUP BY customer_city, customer_state
ORDER BY revenue DESC
LIMIT 20;


-- ============================================================
-- Q8. Which sellers generate the most revenue?
-- ============================================================

SELECT
    seller_id,
    seller_city,
    seller_state,
    ROUND(SUM(item_revenue), 2) AS revenue,
    COUNT(DISTINCT order_id) AS orders,
    COUNT(*) AS order_items,
    ROUND(AVG(review_score), 2) AS avg_review_score
FROM dashboard_order_items
WHERE review_score IS NOT NULL
GROUP BY seller_id, seller_city, seller_state
ORDER BY revenue DESC
LIMIT 20;


-- ============================================================
-- Q9. Which customers have the highest total spending?
-- Useful for customer value analysis.
-- ============================================================

WITH customer_order_totals AS (
    SELECT
        customer_unique_id,
        customer_city,
        customer_state,
        order_id,
        SUM(item_revenue) AS order_revenue
    FROM dashboard_order_items
    GROUP BY customer_unique_id, customer_city, customer_state, order_id
)
SELECT
    customer_unique_id,
    customer_city,
    customer_state,
    COUNT(order_id) AS orders,
    ROUND(SUM(order_revenue), 2) AS total_spent,
    ROUND(AVG(order_revenue), 2) AS average_order_value
FROM customer_order_totals
GROUP BY customer_unique_id, customer_city, customer_state
ORDER BY total_spent DESC
LIMIT 20;


-- ============================================================
-- Q10. Which product categories have the highest freight cost share?
-- Useful for identifying categories where shipping cost may affect profitability/customer experience.
-- ============================================================

SELECT
    product_category,
    ROUND(SUM(price), 2) AS product_revenue,
    ROUND(SUM(freight_value), 2) AS freight_revenue,
    ROUND(100.0 * SUM(freight_value) / SUM(item_revenue), 2) AS freight_share_percent,
    COUNT(DISTINCT order_id) AS orders
FROM dashboard_order_items
GROUP BY product_category
HAVING orders >= 100
ORDER BY freight_share_percent DESC
LIMIT 15;