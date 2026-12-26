with order_metrics as (
    select count(*) as orders,
           count(*) filter (where order_status = 'delivered') as delivered_orders,
           count(*) filter (where order_status = 'delivered' and item_count > 0) as delivered_orders_with_items,
           count(delivered_on_time) as timeliness_eligible,
           count(*) filter (where delivered_on_time) as on_time_orders,
           round(avg(delivery_days), 4) as average_delivery_days,
           round(avg(order_review_score) filter (where order_status = 'delivered'), 4) as average_order_review,
           sum(item_total) filter (where order_status = 'delivered') as delivered_order_total
    from {{ ref('fact_orders') }}
), item_metrics as (
    select count(*) as items, count(*) filter (where order_status = 'delivered') as delivered_items,
           coalesce(sum(item_revenue) filter (where order_status = 'delivered'), 0) as delivered_revenue
    from {{ ref('fact_order_items') }}
), payment_metrics as (
    select count(*) as payments, coalesce(sum(payment_value), 0) as payment_value
    from {{ ref('fact_payments') }}
), review_metrics as (
    select count(*) as review_responses
    from {{ ref('fact_reviews') }}
)
select o.*, i.*, p.*, r.*
from order_metrics o cross join item_metrics i cross join payment_metrics p cross join review_metrics r
