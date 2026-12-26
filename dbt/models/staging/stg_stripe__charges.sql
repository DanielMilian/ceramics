-- Stripe events -> one row per charge.
--  * duplicate events (webhook replays share the charge_id): keep the earliest, remember how many
--  * amounts come in cents; times in UTC -> add Madrid time
--  * no order_id in Stripe: parse it from the description ("Order #1004"); NULL when it can't be parsed
with events as (
    select
        *,
        row_number() over (partition by charge_id order by created, event_id) as rn,
        count(*)     over (partition by charge_id)                            as n_events
    from {{ source('raw', 'stripe_events') }}
    where type = 'charge'
)

select
    charge_id,
    event_id,
    try_cast(regexp_extract(description, '#(\d+)', 1) as integer)  as order_id,
    description,
    cast(created as timestamptz)                                    as created_at_utc,
    cast(cast(created as timestamptz) at time zone 'Europe/Madrid' as timestamp) as created_at_local,
    cast(cast(cast(created as timestamptz) at time zone 'Europe/Madrid' as timestamp) as date) as charge_date,
    cast(cast(amount_cents as integer) / 100.0 as decimal(10, 2))   as amount_eur,
    cast(cast(fee_cents as integer) / 100.0 as decimal(10, 2))      as fee_eur,
    n_events
from events
where rn = 1
