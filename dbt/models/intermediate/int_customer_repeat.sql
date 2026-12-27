-- One row per customer: what we knew at the FIRST order, and what happened after.
-- "Today" is the last order date in the data, never the real date.
with order_category as (
    select
        order_id,
        case
            when bool_or(category = 'mug_gift') then 'mug_gift'
            when bool_or(category = 'planter')  then 'planter'
            else 'other'
        end as category
    from {{ ref('int_order_lines_costed') }}
    group by order_id
),

as_of as (
    select max(order_date) as as_of_date from {{ ref('fct_orders') }}
),

customers as (
    select
        o.customer_id,
        min(o.order_date)                                              as first_order_date,
        max(o.order_date)                                              as last_order_date,
        max(c.category) filter (where o.customer_order_number = 1)     as first_category,
        min(o.order_date) filter (where o.customer_order_number = 2)   as second_order_date,
        count(*)                                                       as n_orders
    from {{ ref('fct_orders') }} o
    join order_category c on c.order_id = o.order_id
    group by o.customer_id
)

select
    customer_id,
    first_order_date,
    last_order_date,
    first_category,
    n_orders,
    date_diff('day', first_order_date, second_order_date)   as days_to_second,
    date_diff('day', first_order_date, as_of_date)          as days_observed,
    -- label only customers with a full 180 days of history, repeaters or not
    case
        when date_diff('day', first_order_date, as_of_date) >= 180
        then coalesce(date_diff('day', first_order_date, second_order_date) <= 180, false)
    end                                                     as repeated_180d,
    as_of_date
from customers
cross join as_of
