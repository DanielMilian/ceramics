-- One row per product: master data + price (from Shopify) + COST after documented fixes.
-- Cost precedence: seed override > parsed sheet value.
with catalog as (
    select * from {{ ref('product_catalog') }}
),

sheet as (
    select * from {{ ref('stg_gsheet__product_costs') }}
),

overrides as (
    select * from {{ ref('cost_overrides') }}
),

prices as (
    select sku, max(unit_price) as unit_price
    from {{ ref('stg_shopify__order_items') }}
    group by sku
)

select
    c.sku,
    c.title,
    c.category,
    c.weight_kg,
    p.unit_price,
    s.unit_cost_eur                                         as sheet_cost_eur,
    coalesce(o.unit_cost_eur, s.unit_cost_eur)              as unit_cost_eur,
    case
        when o.sku is not null then 'override (seed)'
        when s.had_decimal_comma then 'sheet (decimal comma parsed)'
        else 'sheet'
    end                                                     as cost_source,
    cast((p.unit_price - coalesce(o.unit_cost_eur, s.unit_cost_eur)) / p.unit_price as decimal(6, 4)) as sheet_margin_pct
from catalog c
left join sheet s     on s.product_key = c.sheet_key
left join overrides o on o.sku = c.sku
left join prices p    on p.sku = c.sku
