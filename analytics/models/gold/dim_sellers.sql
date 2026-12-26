{{ config(indexes=[{'columns': ['seller_key'], 'unique': true}]) }}

select seller_id as seller_key, seller_city as city, seller_state as state,
       md5(concat_ws('|', seller_zip_code_prefix, seller_city, seller_state)) as location_key
from {{ source('silver', 'sellers') }}
