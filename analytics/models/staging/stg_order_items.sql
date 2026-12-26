select i.*
from {{ source('silver', 'order_items') }} i
inner join {{ ref('stg_orders') }} o using (order_id)
inner join {{ source('silver', 'products') }} p using (product_id)
inner join {{ source('silver', 'sellers') }} s using (seller_id)
