-- Fails when a channel/campaign has two rows for the same day.
select ad_date, channel, campaign, count(*) as n
from {{ ref('stg_ads__daily') }}
group by 1, 2, 3
having count(*) > 1
