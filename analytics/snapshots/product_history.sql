{% snapshot product_history %}
{{
    config(
        enabled=var('enable_product_history', false),
        tags=['product_history'],
        target_schema='product_history',
        unique_key='product_key',
        strategy='check',
        check_cols=['product_category'],
        updated_at='observed_at',
        hard_deletes='ignore',
        post_hook=[
            "create unique index if not exists product_history_one_current on {{ this }} (product_key) where dbt_valid_to is null",
            "create unique index if not exists product_history_version_key on {{ this }} (dbt_scd_id)",
            "create unique index if not exists product_history_start on {{ this }} (product_key, dbt_valid_from)"
        ]
    )
}}

select product_key, product_category,
       coalesce(
           nullif({{ dbt.string_literal(var('product_history_test_time', '')) }}, '')::timestamp,
           timezone('UTC', now())
       ) as observed_at
from {{ source('published_gold', 'dim_products') }}

{% endsnapshot %}
