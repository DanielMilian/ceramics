-- KPIs 1-2 and the repeat share, per month (reporting window, complete costs only).
select
    order_month                                                          as month,
    count(*)                                                             as orders,
    count(distinct customer_id)                                          as customers,
    sum(units)                                                           as units,
    sum(revenue_eur)                                                     as revenue_eur,
    sum(refund_eur)                                                      as refund_eur,
    sum(cogs_eur)                                                        as cogs_eur,
    sum(ship_eur)                                                        as ship_eur,
    sum(fee_eur)                                                         as fee_eur,
    sum(ads_eur)                                                         as ads_eur,
    sum(profit_eur)                                                      as profit_eur,
    cast(sum(profit_eur) / sum(revenue_eur) as decimal(8, 4))            as true_margin_pct,
    cast((sum(revenue_eur) - sum(cogs_eur)) / sum(revenue_eur) as decimal(8, 4)) as sheet_margin_pct,
    cast(sum(ads_eur) / sum(revenue_eur) as decimal(8, 4))               as ads_pct_of_revenue,
    cast(avg(case when is_first_order then 0.0 else 1.0 end) as decimal(8, 4)) as repeat_order_share
from {{ ref('fct_orders') }}
where in_reporting_window and has_carrier_cost
group by order_month
