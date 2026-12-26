-- Meta and Google daily ad spend in one shape.
--  * Meta reports euros; Google reports cost in MICROS (1,000,000 = EUR 1)
--  * campaign names carry the product as text ("Prospecting - Maceta Terracota L"), no SKU:
--    the mapping to SKUs is a seed (campaign_product_map)
with meta as (
    select
        cast(date as date)                          as ad_date,
        'meta'                                      as channel,
        campaign_name                               as campaign,
        cast(amount_spent_eur as decimal(10, 2))    as spend_eur,
        cast(impressions as integer)                as impressions,
        cast(link_clicks as integer)                as clicks
    from {{ source('raw', 'meta_ads_daily') }}
),

google as (
    select
        cast(day as date)                                         as ad_date,
        'google'                                                  as channel,
        campaign,
        cast(cast(cost_micros as bigint) / 1000000.0 as decimal(10, 2)) as spend_eur,
        cast(impressions as integer)                              as impressions,
        cast(clicks as integer)                                   as clicks
    from {{ source('raw', 'google_ads_daily') }}
),

unioned as (
    select * from meta
    union all
    select * from google
)

select
    *,
    trim(split_part(campaign, ' - ', 2)) as campaign_product
from unioned
