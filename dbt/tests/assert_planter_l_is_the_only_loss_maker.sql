-- The story the dashboard tells: the best-seller loses money and nothing else does.
select sku, profit_eur, 'loses money but is not Planter L' as problem
from {{ ref('mart_product_profit') }}
where profit_eur < 0 and sku != 'PLT-L'
union all
select sku, profit_eur, 'Planter L is not loss-making'
from {{ ref('mart_product_profit') }}
where sku = 'PLT-L' and profit_eur >= 0
union all
select sku, revenue_share, 'Planter L is not the best-seller'
from {{ ref('mart_product_profit') }}
where sku = 'PLT-L' and revenue_share < (select max(revenue_share) from {{ ref('mart_product_profit') }})
