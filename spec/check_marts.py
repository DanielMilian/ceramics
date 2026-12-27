"""Phase 3 / step 8: do the dbt MARTS tell the planted story? (reads data/argila.duckdb only)

Run after `dbt build`:  python spec/check_marts.py     (exit code 1 if any check fails)
"""
from pathlib import Path

import duckdb

DB = Path(__file__).resolve().parents[1] / "data" / "argila.duckdb"
con = duckdb.connect(str(DB), read_only=True)
q = lambda sql: con.execute(sql).fetchall()

prod = {r[0]: r for r in q("select sku, profit_per_unit_eur, profit_eur, revenue_share from marts.mart_product_profit")}
sheet_m, true_m = q("""select sum(revenue_eur - cogs_eur) / sum(revenue_eur), sum(profit_eur) / sum(revenue_eur)
                       from marts.mart_product_profit""")[0]
ret = {r[0]: r[1] for r in q("""select first_category, sum(repeat_customers) * 1.0 / sum(customers)
                                from marts.mart_customer_retention group by 1""")}
overall_ret = q("select sum(repeat_customers) * 1.0 / sum(customers) from marts.mart_customer_retention")[0][0]
roi = {r[0]: r[1] for r in q("""select channel, sum(profit_before_ads_eur) / sum(ad_spend_eur)
                                from marts.mart_channel_roi group by 1""")}
n_orders, n_months = q("select (select count(*) from marts.fct_orders), (select count(*) from marts.mart_monthly_kpis)")[0]

card = q("select total_gain_eur from marts.mart_action_card")[0][0]

checks = [
    ("Action card about +1,100 EUR/month (1,000..1,200)", 1000 <= card <= 1200),
    ("fct_orders has 8,078 orders", n_orders == 8078),
    ("17 reporting months (Jun 2025 - Oct 2026)", n_months == 17),
    ("Planter L is #1 by revenue", max(prod.values(), key=lambda r: r[3])[0] == "PLT-L"),
    ("Planter L about -1.70 EUR/unit (-3.0..-0.5)", -3.0 <= float(prod["PLT-L"][1]) <= -0.5),
    ("Planter L is the only loss-making product", [s for s, r in prod.items() if r[2] < 0] == ["PLT-L"]),
    ("Sheet margin ~69% (+-1)", abs(float(sheet_m) - 0.69) <= 0.01),
    ("True margin ~30% (26..34%)", 0.26 <= float(true_m) <= 0.34),
    ("Retention: planter 6..12%", 0.06 <= float(ret["planter"]) <= 0.12),
    ("Retention: mug/gift 27..35%", 0.27 <= float(ret["mug_gift"]) <= 0.35),
    ("Overall repeat rate 20..24%", 0.20 <= float(overall_ret) <= 0.24),
    ("Google returns more per EUR 1 of ads than Meta", roi["google"] > roi["meta"]),
]
print(f"sheet margin {float(sheet_m):.1%} | true margin {float(true_m):.1%} | Planter L {float(prod['PLT-L'][1]):.2f} EUR/unit")
print(f"repeat: planter {float(ret['planter']):.1%} | mug/gift {float(ret['mug_gift']):.1%} | all {float(overall_ret):.1%}"
      f" | ads ROI: meta {float(roi['meta']):.2f} google {float(roi['google']):.2f}\n")
for label, ok in checks:
    print(f"{'OK  ' if ok else 'FAIL'} {label}")
raise SystemExit(0 if all(ok for _, ok in checks) else 1)
