-- Fails for any SKU sold in Shopify that is missing from the catalog.
select distinct i.sku
from {{ ref('stg_shopify__order_items') }} i
left join {{ ref('product_catalog') }} c on c.sku = i.sku
where c.sku is null
