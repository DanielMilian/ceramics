-- Fails when the converted Madrid date differs from the date written in the raw timestamp
-- (Shopify writes local time, so the first 10 characters ARE the Madrid date).
select o.order_id, o.order_date, substr(r.created_at, 1, 10) as raw_local_date
from {{ ref('stg_shopify__orders') }} o
join {{ source('raw', 'shopify_orders') }} r on cast(r.order_id as integer) = o.order_id
where o.order_date != cast(substr(r.created_at, 1, 10) as date)
