{{ config(indexes=[{'columns': ['order_id', 'order_item_id'], 'unique': true}, {'columns': ['product_key']}, {'columns': ['seller_key']}, {'columns': ['order_date']}],
    post_hook="create index if not exists delivered_seller_date on {{ this }} (seller_key, order_date) include (item_revenue) where order_status='delivered'"
) }}

select i.order_id, i.order_item_id, i.product_id as product_key, i.seller_id as seller_key,
       o.customer_key, o.location_key, o.order_date, o.order_status,
       i.shipping_limit_date, i.price, i.freight_value,
       (i.price + i.freight_value)::numeric(17,2) as item_revenue
from {{ ref('stg_order_items') }} i
inner join {{ ref('fact_orders') }} o using (order_id)
