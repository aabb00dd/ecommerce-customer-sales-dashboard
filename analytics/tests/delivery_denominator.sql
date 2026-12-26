select order_id
from {{ ref('fact_orders') }}
where delivered_on_time is distinct from (
    case when order_status = 'delivered'
              and order_delivered_customer_date >= order_purchase_timestamp
              and order_estimated_delivery_date::date >= order_date
         then order_delivered_customer_date::date <= order_estimated_delivery_date::date
    end
)
or (delivery_days is not null and (delivery_days < 0 or order_status <> 'delivered'))
