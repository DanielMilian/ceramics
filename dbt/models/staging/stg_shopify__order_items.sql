select
    cast(line_item_id as integer)            as line_item_id,
    cast(order_id as integer)                as order_id,
    sku,
    title,
    cast(quantity as integer)                as quantity,
    cast(unit_price as decimal(10, 2))       as unit_price,
    cast(line_total as decimal(10, 2))       as line_total
from {{ source('raw', 'shopify_order_items') }}
