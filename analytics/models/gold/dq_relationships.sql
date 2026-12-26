select 'orders' as source_table, o.order_id as record_id, 'customer' as missing_parent
from {{ source('silver', 'orders') }} o
where not exists (select 1 from {{ source('silver', 'customers') }} c where o.customer_id = c.customer_id)
union all
select 'order_items', concat_ws(':', i.order_id, i.order_item_id), 'order'
from {{ source('silver', 'order_items') }} i
where not exists (select 1 from {{ ref('stg_orders') }} o where i.order_id = o.order_id)
union all
select 'order_items', concat_ws(':', i.order_id, i.order_item_id), 'product'
from {{ source('silver', 'order_items') }} i
where not exists (select 1 from {{ source('silver', 'products') }} p where i.product_id = p.product_id)
union all
select 'order_items', concat_ws(':', i.order_id, i.order_item_id), 'seller'
from {{ source('silver', 'order_items') }} i
where not exists (select 1 from {{ source('silver', 'sellers') }} s where i.seller_id = s.seller_id)
union all
select 'order_payments', concat_ws(':', p.order_id, p.payment_sequential), 'order'
from {{ source('silver', 'order_payments') }} p
where not exists (select 1 from {{ ref('stg_orders') }} o where p.order_id = o.order_id)
union all
select 'order_reviews', concat_ws(':', r.order_id, r.review_id), 'order'
from {{ source('silver', 'order_reviews') }} r
where not exists (select 1 from {{ ref('stg_orders') }} o where r.order_id = o.order_id)
