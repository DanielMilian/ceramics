-- Reconciliation: every euro in the sources must end up on an order line (tolerance EUR 0.50).
-- Returns one row per measure that does not match.
with l as (
    select sum(revenue_eur) as revenue, sum(refund_eur) as refunds, sum(ship_eur) as ship,
           sum(fee_eur) as fees, sum(ads_eur) as ads
    from {{ ref('int_order_lines_costed') }}
),

src as (
    select
        (select sum(subtotal) from {{ ref('stg_shopify__orders') }}) as revenue,
        (select sum(amount) from {{ ref('stg_shopify__refunds') }}) as refunds,
        (select sum(c.amount_eur - o.shipping_charged)
           from {{ ref('stg_carrier__shipments') }} c
           join {{ ref('stg_shopify__orders') }} o on o.order_name = c.order_name) as ship,
        (select sum(ch.fee_eur)
           from {{ ref('stg_stripe__charges') }} ch
           join {{ ref('stg_shopify__orders') }} o on o.order_id = ch.order_id) as fees,
        (select sum(spend_eur) from {{ ref('stg_ads__daily') }}) as ads
)

select 'revenue' as measure, l.revenue as allocated, src.revenue as source from l, src where abs(l.revenue - src.revenue) > 0.5
union all select 'refunds', l.refunds, src.refunds from l, src where abs(l.refunds - src.refunds) > 0.5
union all select 'shipping', l.ship, src.ship from l, src where abs(l.ship - src.ship) > 0.5
union all select 'fees', l.fees, src.fees from l, src where abs(l.fees - src.fees) > 0.5
union all select 'ads', l.ads, src.ads from l, src where abs(l.ads - src.ads) > 0.5
