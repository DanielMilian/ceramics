-- Refund events (negative cents in Stripe) -> positive euros, linked to the original charge.
select
    event_id,
    charge_id,
    try_cast(regexp_extract(description, '#(\d+)', 1) as integer)   as order_id,
    cast(created as timestamptz)                                    as created_at_utc,
    cast(cast(cast(created as timestamptz) at time zone 'Europe/Madrid' as timestamp) as date) as refund_date,
    cast(abs(cast(amount_cents as integer)) / 100.0 as decimal(10, 2)) as amount_eur
from {{ source('raw', 'stripe_events') }}
where type = 'refund'
