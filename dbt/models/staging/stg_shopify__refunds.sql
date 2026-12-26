-- One row per refunded line item (an order can have several refund rows).
select
    cast(refund_id as integer)               as refund_id,
    cast(order_id as integer)                as order_id,
    cast(line_item_id as integer)            as line_item_id,
    sku,
    cast(quantity as integer)                as quantity,
    cast(amount as decimal(10, 2))           as amount,
    reason,
    cast(cast(created_at as timestamptz) at time zone 'Europe/Madrid' as timestamp) as created_at_local,
    cast(cast(cast(created_at as timestamptz) at time zone 'Europe/Madrid' as timestamp) as date) as refund_date
from {{ source('raw', 'shopify_refunds') }}
