-- KPI 3: where did the money go, per product (reporting window, complete costs only).
with agg as (
    select
        sku,
        sum(quantity)               as units,
        sum(revenue_eur)            as revenue_eur,
        sum(refund_eur)             as refund_eur,
        sum(cogs_eur)               as cogs_eur,
        sum(ship_eur)               as ship_eur,
        sum(fee_eur)                as fee_eur,
        sum(ads_eur)                as ads_eur,
        sum(profit_before_ads_eur)  as profit_before_ads_eur,
        sum(profit_eur)             as profit_eur
    from {{ ref('int_order_lines_costed') }}
    where in_reporting_window and has_carrier_cost
    group by sku
)

select
    p.sku,
    p.title,
    p.category,
    p.unit_price,
    p.unit_cost_eur,
    a.units,
    a.revenue_eur,
    a.refund_eur,
    a.cogs_eur,
    a.ship_eur,
    a.fee_eur,
    a.ads_eur,
    a.profit_before_ads_eur,
    a.profit_eur,
    cast(a.profit_eur / a.units as decimal(10, 2))                      as profit_per_unit_eur,
    cast(a.profit_eur / a.revenue_eur as decimal(8, 4))                 as true_margin_pct,
    cast((a.revenue_eur - a.cogs_eur) / a.revenue_eur as decimal(8, 4)) as sheet_margin_pct,
    cast(a.revenue_eur / sum(a.revenue_eur) over () as decimal(8, 4))   as revenue_share,
    a.profit_eur < 0                                                    as is_loss_making
from agg a
join {{ ref('dim_product') }} p on p.sku = a.sku
