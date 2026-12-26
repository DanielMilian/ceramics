-- Marta's hand-kept cost sheet. Staging only PARSES it and flags problems; fixes live in a seed.
--  * names are typed by hand -> product_key = lower(trim(name)) for the name->SKU seed
--  * "8,5" (decimal comma, stored as text) -> 8.50
--  * a blank cost stays NULL (flagged). Costs that parse but are wrong (110 instead of 11) are caught
--    later, where the price is known (test: cost < price)
select
    product                                            as product_raw,
    lower(trim(product))                               as product_key,
    unit_cost_eur                                      as unit_cost_raw,
    try_cast(replace(trim(unit_cost_eur), ',', '.') as decimal(10, 2)) as unit_cost_eur,
    coalesce(contains(unit_cost_eur, ','), false)      as had_decimal_comma,
    cast(last_updated as date)                         as last_updated,
    notes
from {{ source('raw', 'gsheet_product_costs') }}
