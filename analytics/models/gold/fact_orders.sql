{{ config(indexes=[{'columns': ['order_id'], 'unique': true}, {'columns': ['order_date']}, {'columns': ['customer_key']}, {'columns': ['location_key']}]) }}

with item_sales as (
    select order_id, count(*) as item_count, sum(price + freight_value) as item_total
    from {{ ref('stg_order_items') }} group by order_id
), review_summary as (
    select r.order_id, avg(r.review_score) as order_review_score
    from {{ source('silver', 'order_reviews') }} r
    group by r.order_id
)
select o.order_id, o.customer_id as customer_key,
       md5(concat_ws('|', c.customer_zip_code_prefix, c.customer_city, c.customer_state)) as location_key,
       o.order_purchase_timestamp::date as order_date, o.order_status,
       o.order_purchase_timestamp, o.order_approved_at, o.order_delivered_carrier_date,
       o.order_delivered_customer_date, o.order_estimated_delivery_date,
       coalesce(i.item_count, 0) as item_count,
       coalesce(i.item_total, 0)::numeric(18,2) as item_total,
       case when o.order_status = 'delivered'
                  and o.order_delivered_customer_date >= o.order_purchase_timestamp
            then extract(epoch from (o.order_delivered_customer_date - o.order_purchase_timestamp)) / 86400
       end::numeric(14,6) as delivery_days,
       case when o.order_status = 'delivered'
                  and o.order_delivered_customer_date >= o.order_purchase_timestamp
                  and o.order_estimated_delivery_date::date >= o.order_purchase_timestamp::date
            then o.order_delivered_customer_date::date <= o.order_estimated_delivery_date::date
       end as delivered_on_time,
       r.order_review_score::numeric(12,6) as order_review_score
from {{ ref('stg_orders') }} o
inner join {{ source('silver', 'customers') }} c using (customer_id)
left join item_sales i using (order_id)
left join review_summary r using (order_id)
