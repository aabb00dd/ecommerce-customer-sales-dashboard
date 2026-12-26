select o.*
from {{ source('silver', 'orders') }} o
inner join {{ source('silver', 'customers') }} c using (customer_id)
