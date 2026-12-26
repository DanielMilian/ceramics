-- Shopify exports local time with an offset; keep UTC and add Madrid local time + date.
-- All business reporting uses order_date (Madrid), never the UTC date.
with src as (
    select * from {{ source('raw', 'shopify_orders') }}
)

select
    cast(order_id as integer)                          as order_id,
    order_name,
    cast(customer_id as integer)                       as customer_id,
    cast(created_at as timestamptz)                    as created_at_utc,
    cast(cast(created_at as timestamptz) at time zone 'Europe/Madrid' as timestamp) as created_at_local,
    cast(cast(cast(created_at as timestamptz) at time zone 'Europe/Madrid' as timestamp) as date) as order_date,
    shipping_country,
    currency,
    cast(subtotal as decimal(10, 2))                   as subtotal,
    cast(shipping_charged as decimal(10, 2))           as shipping_charged,
    cast(total as decimal(10, 2))                      as total,
    utm_source
from src
