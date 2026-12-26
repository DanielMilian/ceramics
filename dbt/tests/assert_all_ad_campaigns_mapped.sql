-- Fails for any ad campaign whose product text is not in the catalog (spend would be lost).
select distinct a.campaign_product
from {{ ref('stg_ads__daily') }} a
left join {{ ref('product_catalog') }} c on c.ad_name = a.campaign_product
where c.sku is null
