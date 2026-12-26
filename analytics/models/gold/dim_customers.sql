{{ config(indexes=[{'columns': ['customer_key'], 'unique': true}, {'columns': ['customer_unique_id']}]) }}

with activity as (
    select c.customer_unique_id, count(*) as delivered_orders
    from {{ ref('stg_orders') }} o
    join {{ source('silver', 'customers') }} c using (customer_id)
    where o.order_status = 'delivered'
    group by c.customer_unique_id
)
select c.customer_id as customer_key, c.customer_unique_id,
       case coalesce(a.delivered_orders, 0)
           when 0 then 'No delivered orders'
           when 1 then 'One delivered order'
           when 2 then 'Two delivered orders'
           else 'Three or more delivered orders'
       end as customer_segment
from {{ source('silver', 'customers') }} c
left join activity a using (customer_unique_id)
