-- One row: the ESTIMATED monthly gain of the two actions. Assumption-based, not measured.
with lines as (
    select * from {{ ref('int_order_lines_costed') }}
    where in_reporting_window and has_carrier_cost
),

months as (
    select count(distinct order_month) as n_months from lines
),

-- profit before ads per EUR 1 of ads, for the group we cut and the group we boost
ratios as (
    select
        sum(profit_before_ads_eur) filter (where sku in ('PLT-L', 'PLT-S'))
            / sum(ads_eur) filter (where sku in ('PLT-L', 'PLT-S'))  as planter_return,
        sum(profit_before_ads_eur) filter (where sku in ('MUG-2', 'GFT-1'))
            / sum(ads_eur) filter (where sku in ('MUG-2', 'GFT-1'))  as mug_gift_return
    from lines
),

-- planter orders that would lose free shipping under the higher threshold
affected as (
    select order_id, sum(profit_before_ads_eur) as pre_ads_eur
    from lines
    group by order_id
    having bool_or(sku in ('PLT-L', 'PLT-S'))
       and sum(revenue_eur) >= {{ var('old_free_shipping_eur') }}
       and sum(revenue_eur) <  {{ var('new_free_shipping_eur') }}
),

threshold as (
    select count(*) as n_orders, sum(pre_ads_eur) as pre_ads_eur from affected
),

estimate as (
    select
        {{ var('ad_shift_eur') }}
            * ({{ var('ad_marginal_efficiency') }} * r.mug_gift_return - r.planter_return) as ad_shift_gain,
        ( {{ var('threshold_keep_share') }} * {{ var('shipping_fee_eur') }} * t.n_orders
          - (1 - {{ var('threshold_keep_share') }}) * t.pre_ads_eur ) / m.n_months         as threshold_gain,
        t.n_orders * 1.0 / m.n_months                                                     as affected_orders
    from ratios r, threshold t, months m
)

select
    {{ var('ad_shift_eur') }}                                   as ad_shift_eur,
    {{ var('ad_marginal_efficiency') }}                         as ad_marginal_efficiency,
    {{ var('old_free_shipping_eur') }}                          as old_free_shipping_eur,
    {{ var('new_free_shipping_eur') }}                          as new_free_shipping_eur,
    {{ var('threshold_keep_share') }}                           as threshold_keep_share,
    cast(affected_orders as double)                             as affected_orders_per_month,
    cast(ad_shift_gain as double)                               as ad_shift_gain_eur,
    cast(threshold_gain as double)                              as threshold_gain_eur,
    cast(ad_shift_gain + threshold_gain as double)              as total_gain_eur
from estimate
