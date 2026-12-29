{{ config(enabled=var('enable_product_history', false), materialized='table', tags=['product_history']) }}

select i.order_id, i.order_item_id, i.product_key,
       o.order_purchase_timestamp as purchased_at,
       h.dbt_scd_id as product_version_key,
       h.product_category as product_category_asof
from {{ source('published_gold', 'fact_order_items') }} i
join {{ source('published_gold', 'fact_orders') }} o using (order_id)
left join {{ ref('product_history') }} h
  on h.product_key = i.product_key
 and o.order_purchase_timestamp >= h.dbt_valid_from
 and (o.order_purchase_timestamp < h.dbt_valid_to or h.dbt_valid_to is null)
