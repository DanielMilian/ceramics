-- Fails (returns rows) when an order's subtotal differs from the sum of its lines.
select o.order_id, o.subtotal, sum(i.line_total) as items_total
from {{ ref('stg_shopify__orders') }} o
join {{ ref('stg_shopify__order_items') }} i using (order_id)
group by 1, 2
having abs(o.subtotal - sum(i.line_total)) > 0.005
