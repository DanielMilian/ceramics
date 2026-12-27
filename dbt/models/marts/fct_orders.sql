-- One row per order: revenue, every allocated cost, profit, and where the order sits in the customer's history.
with lines as (
    select * from {{ ref('int_order_lines_costed') }}
),

order_costs as (
    select
        order_id,
        sum(quantity)               as units,
        sum(refund_eur)             as refund_eur,
        sum(cogs_eur)               as cogs_eur,
        sum(ship_eur)               as ship_eur,
        sum(fee_eur)                as fee_eur,
        sum(ads_eur)                as ads_eur,
        sum(profit_before_ads_eur)  as profit_before_ads_eur,
        sum(profit_eur)             as profit_eur
    from lines
    group by order_id
),

orders as (
    select * from {{ ref('stg_shopify__orders') }}
),

numbered as (
    select order_id, row_number() over (partition by customer_id order by order_id) as customer_order_number
    from orders
)

select
    o.order_id,
    o.order_name,
    o.order_date,
    date_trunc('month', o.order_date)                      as order_month,
    o.customer_id,
    o.utm_source,
    o.shipping_country,
    o.subtotal                                             as revenue_eur,
    o.shipping_charged                                     as shipping_charged_eur,
    o.total                                                as total_eur,
    c.units,
    c.refund_eur,
    c.cogs_eur,
    c.ship_eur,
    c.fee_eur,
    c.ads_eur,
    c.profit_before_ads_eur,
    c.profit_eur,
    n.customer_order_number,
    n.customer_order_number = 1                            as is_first_order,
    c.ship_eur is not null                                 as has_carrier_cost,
    o.order_date < cast('{{ var("reporting_end_date") }}' as date) as in_reporting_window
from orders o
join order_costs c on c.order_id = o.order_id
join numbered n    on n.order_id = o.order_id
