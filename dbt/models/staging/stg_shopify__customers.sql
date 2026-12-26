select
    cast(customer_id as integer) as customer_id,
    email,
    country,
    cast(created_date as date) as first_order_date
from {{ source('raw', 'shopify_customers') }}
