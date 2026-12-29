-- Replace the seller key and date bounds in the three literals before executing.
-- Aggregate the indexed item slice before the analytical window.
with daily as (
    select order_date, sum(item_revenue) as delivered_revenue
    from {{ ref('fact_order_items') }}
    where order_status = 'delivered'
      and seller_key = '{{ var("seller_trend_key", "") | replace("'", "''") }}'
      and order_date >= date '2018-07-01' and order_date < date '2018-08-01'
    group by order_date
)
select order_date, delivered_revenue,
       sum(delivered_revenue) over (
           order by order_date rows between unbounded preceding and current row
       ) as month_to_date_revenue
from daily
order by order_date
