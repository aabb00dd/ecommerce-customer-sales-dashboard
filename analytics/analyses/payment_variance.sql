-- Differences flag orders for investigation. Payments and item totals have independent meanings.
with payment as (
    select order_id, sum(payment_value) as paid
    from {{ ref('fact_payments') }} group by order_id
)
select o.order_id, o.order_status, o.item_total, coalesce(p.paid, 0) as paid,
       coalesce(p.paid, 0) - o.item_total as difference
from {{ ref('fact_orders') }} o left join payment p using (order_id)
where abs(coalesce(p.paid, 0) - o.item_total) > 0.01
