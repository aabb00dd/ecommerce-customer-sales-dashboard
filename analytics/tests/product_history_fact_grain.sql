{{ config(enabled=var('enable_product_history', false), tags=['product_history']) }}

select order_id, order_item_id
from {{ ref('fact_item_product_asof') }}
group by 1, 2
having count(*) <> 1
