{{ config(indexes=[{'columns': ['location_key'], 'unique': true}]) }}

with observed as (
    select customer_zip_code_prefix as zip_prefix, customer_city as city, customer_state as state
    from {{ source('silver', 'customers') }}
    union
    select seller_zip_code_prefix, seller_city, seller_state
    from {{ source('silver', 'sellers') }}
), centres as (
    select geolocation_zip_code_prefix as zip_prefix, geolocation_city as city,
           geolocation_state as state, avg(geolocation_lat) as latitude, avg(geolocation_lng) as longitude
    from {{ source('silver', 'geolocation') }}
    group by 1, 2, 3
)
select md5(concat_ws('|', o.zip_prefix, o.city, o.state)) as location_key,
       o.zip_prefix, o.city, o.state, 'Brazil'::text as country,
       round(g.latitude, 6) as latitude, round(g.longitude, 6) as longitude
from observed o
left join centres g using (zip_prefix, city, state)
