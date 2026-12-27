-- THE reconciliation test: for every order paid through Stripe,
--   Stripe (charged - refunded)  must equal  Shopify (order total - refunded).
-- Orders without a charge and charges without an order are excluded here: they are the known,
-- separately reported problems (see the warn tests on stg_stripe__charges).
with shopify as (
    select o.order_id, o.total - coalesce(r.refunded, 0) as expected
    from {{ ref('stg_shopify__orders') }} o
    left join (
        select order_id, sum(amount) as refunded
        from {{ ref('stg_shopify__refunds') }}
        group by order_id
    ) r on r.order_id = o.order_id
),

stripe as (
    select c.order_id, c.amount_eur - coalesce(r.refunded, 0) as received
    from {{ ref('stg_stripe__charges') }} c
    left join (
        select order_id, sum(amount_eur) as refunded
        from {{ ref('stg_stripe__refunds') }}
        group by order_id
    ) r on r.order_id = c.order_id
    where c.order_id is not null
)

select s.order_id, s.expected, t.received
from shopify s
join stripe t on t.order_id = s.order_id
where abs(s.expected - t.received) > 0.005
