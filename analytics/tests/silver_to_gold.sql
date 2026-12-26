with source_orders as (
    select o.order_id, o.order_status
    from {{ source('silver', 'orders') }} o join {{ source('silver', 'customers') }} c using (customer_id)
), expected as (
    select
        (select count(*) from source_orders) as orders,
        (select count(*) from source_orders where order_status = 'delivered') as delivered_orders,
        (select count(*) from {{ source('silver', 'order_items') }} i
         join source_orders o using (order_id)
         join {{ source('silver', 'products') }} p using (product_id)
         join {{ source('silver', 'sellers') }} s using (seller_id)) as items,
        (select coalesce(sum(i.price + i.freight_value), 0)
         from {{ source('silver', 'order_items') }} i
         join source_orders o using (order_id)
         join {{ source('silver', 'products') }} p using (product_id)
         join {{ source('silver', 'sellers') }} s using (seller_id)
         where o.order_status = 'delivered') as delivered_revenue,
        (select count(*) from {{ source('silver', 'order_payments') }} p
         join source_orders o using (order_id)) as payments,
        (select coalesce(sum(payment_value), 0) from {{ source('silver', 'order_payments') }} p
         join source_orders o using (order_id)) as payment_value,
        (select count(*) from {{ source('silver', 'order_reviews') }} r
         join source_orders o using (order_id)) as review_responses
)
select 'source_target_mismatch' as issue
where exists (
    select * from expected
    except
    select orders, delivered_orders, items, delivered_revenue, payments, payment_value, review_responses
    from {{ ref('kpi_reconciliation') }}
)
