-- Catches costs that parse fine but are wrong (e.g. 110 instead of 11): cost must be below price.
select sku, unit_price, unit_cost_eur
from {{ ref('dim_product') }}
where unit_cost_eur >= unit_price
