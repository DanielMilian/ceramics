-- KPI 4: do customers come back? Grain: first-order month x category of the FIRST basket.
-- Category priority: mug_gift beats planter beats other (same rule as the generator checks).
-- Uses ALL orders (a repeat order is a repeat order whatever the month); sum customers and
-- repeat_customers before dividing when you aggregate further.
with order_category as (
    select
        o.order_id,
        o.customer_id,
        o.order_date,
        case
            when bool_or(l.category = 'mug_gift') then 'mug_gift'
            when bool_or(l.category = 'planter')  then 'planter'
            else 'other'
        end as category
    from {{ ref('fct_orders') }} o
    join {{ ref('int_order_lines_costed') }} l on l.order_id = o.order_id
    group by o.order_id, o.customer_id, o.order_date
),

customers as (
    select
        customer_id,
        min(order_date)                                    as first_order_date,
        arg_min(category, order_id)                        as first_category,
        count(*)                                           as n_orders
    from order_category
    group by customer_id
)

select
    date_trunc('month', first_order_date)                  as cohort_month,
    first_category,
    count(*)                                               as customers,
    sum(case when n_orders >= 2 then 1 else 0 end)         as repeat_customers,
    cast(avg(case when n_orders >= 2 then 1.0 else 0.0 end) as decimal(8, 4)) as repeat_rate
from customers
group by 1, 2
