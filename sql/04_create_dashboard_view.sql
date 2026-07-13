DROP VIEW IF EXISTS dashboard_order_items;

CREATE VIEW dashboard_order_items AS

WITH payment_summary AS (
    SELECT
        order_id,
        GROUP_CONCAT(DISTINCT payment_type) AS payment_types,
        SUM(payment_value) AS total_payment_value,
        MAX(payment_installments) AS max_payment_installments
    FROM order_payments
    GROUP BY order_id
)

SELECT
    o.order_id,
    o.customer_id,
    c.customer_unique_id,
    c.customer_city,
    c.customer_state,

    o.order_status,
    o.order_purchase_timestamp,
    o.order_approved_at,
    o.order_delivered_carrier_date,
    o.order_delivered_customer_date,
    o.order_estimated_delivery_date,

    oi.order_item_id,
    oi.product_id,
    oi.seller_id,
    oi.price,
    oi.freight_value,
    ROUND(oi.price + oi.freight_value, 2) AS item_revenue,

    p.product_category_name,
    COALESCE(ct.product_category_name_english, p.product_category_name, 'unknown') AS product_category,

    s.seller_city,
    s.seller_state,

    r.review_score,

    ps.payment_types,
    ps.total_payment_value,
    ps.max_payment_installments,

    ROUND(
        julianday(o.order_delivered_customer_date) - julianday(o.order_purchase_timestamp),
        1
    ) AS delivery_days,

    CASE
        WHEN o.order_delivered_customer_date <= o.order_estimated_delivery_date THEN 1
        ELSE 0
    END AS delivered_on_time

FROM orders o
LEFT JOIN customers c
    ON o.customer_id = c.customer_id
LEFT JOIN order_items oi
    ON o.order_id = oi.order_id
LEFT JOIN products p
    ON oi.product_id = p.product_id
LEFT JOIN category_translation ct
    ON p.product_category_name = ct.product_category_name
LEFT JOIN sellers s
    ON oi.seller_id = s.seller_id
LEFT JOIN order_reviews r
    ON o.order_id = r.order_id
LEFT JOIN payment_summary ps
    ON o.order_id = ps.order_id

WHERE o.order_status = 'delivered';