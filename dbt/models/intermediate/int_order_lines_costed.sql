-- One row per order line with EVERY cost attached. Allocation rules (documented, tested):
--   shipping : (carrier cost - shipping charged to the customer) split across the order's lines by WEIGHT
--   fees     : Stripe fee of the order split across lines by REVENUE share
--   refunds  : refunded euros of exactly that line item
--   COGS     : quantity x corrected unit cost (dim_product)
--   ads      : monthly ad spend of the SKU / units of that SKU sold that month, x quantity
with orders as (
    select * from {{ ref('stg_shopify__orders') }}
),

items as (
    select * from {{ ref('stg_shopify__order_items') }}
),

products as (
    select sku, category, weight_kg, unit_cost_eur from {{ ref('dim_product') }}
),

carrier as (
    select order_name, amount_eur as carrier_cost_eur from {{ ref('stg_carrier__shipments') }}
),

order_fees as (
    select order_id, sum(fee_eur) as fee_eur
    from {{ ref('stg_stripe__charges') }}
    where order_id is not null
    group by order_id
),

line_refunds as (
    select line_item_id, sum(amount) as refund_eur
    from {{ ref('stg_shopify__refunds') }}
    group by line_item_id
),

lines as (
    select
        i.line_item_id,
        i.order_id,
        o.order_date,
        date_trunc('month', o.order_date)                 as order_month,
        o.customer_id,
        o.utm_source,
        i.sku,
        p.category,
        i.quantity,
        i.line_total                                      as revenue_eur,
        coalesce(r.refund_eur, 0)                         as refund_eur,
        i.quantity * p.unit_cost_eur                      as cogs_eur,
        i.quantity * p.weight_kg                          as line_kg,
        o.subtotal,
        o.shipping_charged,
        c.carrier_cost_eur,
        coalesce(f.fee_eur, 0)                            as order_fee_eur
    from items i
    join orders o         on o.order_id = i.order_id
    join products p       on p.sku = i.sku
    left join carrier c   on c.order_name = o.order_name
    left join order_fees f on f.order_id = i.order_id
    left join line_refunds r on r.line_item_id = i.line_item_id
),

ad_spend as (
    select c.sku, date_trunc('month', a.ad_date) as month, sum(a.spend_eur) as spend_eur
    from {{ ref('stg_ads__daily') }} a
    join {{ ref('product_catalog') }} c on c.ad_name = a.campaign_product
    group by 1, 2
),

units as (
    select sku, order_month as month, sum(quantity) as units from lines group by 1, 2
),

ads_per_unit as (
    select s.sku, s.month, s.spend_eur / u.units as ads_per_unit
    from ad_spend s
    join units u on u.sku = s.sku and u.month = s.month
),

allocated as (
    select
        l.line_item_id, l.order_id, l.order_date, l.order_month, l.customer_id, l.utm_source,
        l.sku, l.category, l.quantity, l.revenue_eur, l.refund_eur, l.cogs_eur,
        (l.carrier_cost_eur - l.shipping_charged) * l.line_kg
            / sum(l.line_kg) over (partition by l.order_id)           as ship_eur,
        l.order_fee_eur * l.revenue_eur / l.subtotal                  as fee_eur,
        l.quantity * a.ads_per_unit                                   as ads_eur,
        l.carrier_cost_eur is not null                                as has_carrier_cost,
        l.order_date < cast('{{ var("reporting_end_date") }}' as date) as in_reporting_window
    from lines l
    left join ads_per_unit a on a.sku = l.sku and a.month = l.order_month
)

select
    line_item_id, order_id, order_date, order_month, customer_id, utm_source, sku, category, quantity,
    cast(revenue_eur as decimal(12, 4))                                   as revenue_eur,
    cast(refund_eur as decimal(12, 4))                                    as refund_eur,
    cast(cogs_eur as decimal(12, 4))                                      as cogs_eur,
    cast(ship_eur as decimal(12, 4))                                      as ship_eur,
    cast(fee_eur as decimal(12, 4))                                       as fee_eur,
    cast(ads_eur as decimal(12, 4))                                       as ads_eur,
    cast(revenue_eur - refund_eur - cogs_eur - ship_eur - fee_eur as decimal(12, 4))           as profit_before_ads_eur,
    cast(revenue_eur - refund_eur - cogs_eur - ship_eur - fee_eur - ads_eur as decimal(12, 4)) as profit_eur,
    has_carrier_cost,
    in_reporting_window
from allocated
