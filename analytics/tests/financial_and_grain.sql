with item_rollup as (
    select order_id, count(*) as item_count, sum(item_revenue) as item_total
    from {{ ref('fact_order_items') }} group by order_id
), discrepancies as (
    select 'invalid_item' as reason, order_id
    from {{ ref('fact_order_items') }}
    where price < 0 or freight_value < 0 or item_revenue <> price + freight_value
    union all
    select 'multiple_item_keys', order_id
    from {{ ref('fact_order_items') }}
    group by order_id, order_item_id having count(*) > 1
    union all
    select 'invalid_payment', order_id
    from {{ ref('fact_payments') }}
    where payment_value < 0 or payment_sequential <= 0 or payment_installments < 0
    union all
    select 'multiple_payment_keys', order_id
    from {{ ref('fact_payments') }}
    group by order_id, payment_sequential having count(*) > 1
    union all
    select 'invalid_review', order_id
    from {{ ref('fact_reviews') }}
    where review_score not between 1 and 5
    union all
    select 'multiple_review_keys', order_id
    from {{ ref('fact_reviews') }}
    group by order_id, review_id having count(*) > 1
    union all
    select 'order_item_rollup', o.order_id
    from {{ ref('fact_orders') }} o left join item_rollup i using (order_id)
    where o.item_count <> coalesce(i.item_count, 0) or o.item_total <> coalesce(i.item_total, 0)
)
select * from discrepancies
