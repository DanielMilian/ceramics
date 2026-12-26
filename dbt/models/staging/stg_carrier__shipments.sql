-- One row per shipment from the 36 monthly invoice files. `reference` is the Shopify order name.
select
    carrier,
    invoice_month,
    tracking_number,
    cast(ship_date as date)                       as ship_date,
    reference                                     as order_name,
    destination_country,
    cast(billed_weight_kg as decimal(5, 1))       as billed_weight_kg,
    cast(amount_eur as decimal(10, 2))            as amount_eur,
    regexp_extract(filename, '[^/]+$')            as source_file
from {{ source('raw', 'carrier_invoices') }}
