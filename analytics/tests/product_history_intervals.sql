{{ config(enabled=var('enable_product_history', false), tags=['product_history']) }}

with versions as (
    select *,
           lead(dbt_valid_from) over (partition by product_key order by dbt_valid_from) as next_start
    from {{ ref('product_history') }}
)
select product_key, dbt_valid_from, dbt_valid_to
from versions
where (dbt_valid_to <= dbt_valid_from)
   or (next_start is not null and dbt_valid_to is distinct from next_start)
   or (next_start is null and dbt_valid_to is not null)
