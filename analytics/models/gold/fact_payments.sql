{{ config(indexes=[{'columns': ['order_id', 'payment_sequential'], 'unique': true}, {'columns': ['order_date']}]) }}

select p.order_id, p.payment_sequential, o.customer_key, o.location_key, o.order_date,
       o.order_status, p.payment_type, p.payment_installments, p.payment_value
from {{ source('silver', 'order_payments') }} p
inner join {{ ref('fact_orders') }} o using (order_id)
