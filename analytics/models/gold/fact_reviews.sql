{{ config(indexes=[{'columns': ['order_id', 'review_id'], 'unique': true}, {'columns': ['order_date']}]) }}

select r.order_id, r.review_id, o.customer_key, o.location_key, o.order_date,
       o.order_status, r.review_score, r.review_creation_date, r.review_answer_timestamp
from {{ source('silver', 'order_reviews') }} r
inner join {{ ref('fact_orders') }} o using (order_id)
