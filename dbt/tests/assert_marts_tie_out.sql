-- The product mart and the monthly mart must add up to the same totals (tolerance EUR 0.50).
with p as (select sum(profit_eur) as profit, sum(revenue_eur) as revenue from {{ ref('mart_product_profit') }}),
     m as (select sum(profit_eur) as profit, sum(revenue_eur) as revenue from {{ ref('mart_monthly_kpis') }})
select 'profit' as measure, p.profit as products, m.profit as months from p, m where abs(p.profit - m.profit) > 0.5
union all
select 'revenue', p.revenue, m.revenue from p, m where abs(p.revenue - m.revenue) > 0.5
