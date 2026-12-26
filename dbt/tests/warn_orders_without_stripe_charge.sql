{{ config(severity='warn') }}
-- Known data problem: orders paid outside Stripe have no charge. Shown as a warning, not an error.
select o.order_id, o.order_name, o.total
from {{ ref('stg_shopify__orders') }} o
left join {{ ref('stg_stripe__charges') }} c using (order_id)
where c.charge_id is null
