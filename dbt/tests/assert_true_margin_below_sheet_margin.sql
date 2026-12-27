-- "Where did my money go?": in every month the true margin must be below what the sheet suggests.
select month, true_margin_pct, sheet_margin_pct
from {{ ref('mart_monthly_kpis') }}
where true_margin_pct >= sheet_margin_pct
