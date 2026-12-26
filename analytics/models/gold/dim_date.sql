{{ config(indexes=[{'columns': ['date_day'], 'unique': true}]) }}

with bounds as (
    select date_trunc('year', coalesce(min(order_purchase_timestamp), timestamp '2016-01-01')) as first_day,
           date_trunc('year', coalesce(max(order_purchase_timestamp), timestamp '2016-01-01')) as last_year
    from {{ ref('stg_orders') }}
)
select d::date as date_day,
       extract(year from d)::int as year,
       extract(quarter from d)::int as quarter,
       extract(month from d)::int as month_number,
       to_char(d, 'YYYY-MM') as year_month,
       date_trunc('month', d)::date as month_start,
       extract(isodow from d)::int as weekday_number
from bounds
cross join lateral generate_series(first_day, last_year + interval '1 year - 1 day', interval '1 day') as d
