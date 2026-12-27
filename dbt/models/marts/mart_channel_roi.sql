-- KPI 5: profit per EUR 1 of ad spend, by channel and month (only orders attributed to meta/google).
-- Profit is taken BEFORE ads (ads are the denominator).
with profit as (
    select
        order_month                         as month,
        utm_source                          as channel,
        count(distinct order_id)            as orders,
        sum(revenue_eur)                    as revenue_eur,
        sum(profit_before_ads_eur)          as profit_before_ads_eur
    from {{ ref('int_order_lines_costed') }}
    where in_reporting_window and has_carrier_cost and utm_source in ('meta', 'google')
    group by 1, 2
),

spend as (
    select date_trunc('month', ad_date) as month, channel, sum(spend_eur) as ad_spend_eur
    from {{ ref('stg_ads__daily') }}
    where ad_date < cast('{{ var("reporting_end_date") }}' as date)
    group by 1, 2
)

select
    s.month,
    s.channel,
    p.orders,
    p.revenue_eur,
    p.profit_before_ads_eur,
    s.ad_spend_eur,
    cast(p.profit_before_ads_eur / s.ad_spend_eur as decimal(8, 3)) as profit_per_eur_ads
from spend s
join profit p on p.month = s.month and p.channel = s.channel
