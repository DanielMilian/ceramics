-- Fails when a matched Stripe charge differs from the Shopify order total.
select c.charge_id, c.order_id, c.amount_eur, o.total
from {{ ref('stg_stripe__charges') }} c
join {{ ref('stg_shopify__orders') }} o using (order_id)
where c.amount_eur != o.total
