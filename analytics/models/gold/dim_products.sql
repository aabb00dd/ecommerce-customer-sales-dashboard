{{ config(indexes=[{'columns': ['product_key'], 'unique': true}]) }}

select p.product_id as product_key,
       coalesce(t.product_category_name_english, p.product_category_name, 'unknown') as product_category
from {{ source('silver', 'products') }} p
left join {{ source('silver', 'category_translation') }} t using (product_category_name)
