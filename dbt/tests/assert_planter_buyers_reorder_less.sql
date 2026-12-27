-- Retention story: planter-first customers come back less often than mug/gift-first customers.
with r as (
    select first_category, sum(repeat_customers) * 1.0 / sum(customers) as rate
    from {{ ref('mart_customer_retention') }}
    group by first_category
)
select p.rate as planter_rate, m.rate as mug_gift_rate
from r p, r m
where p.first_category = 'planter' and m.first_category = 'mug_gift' and p.rate >= m.rate
