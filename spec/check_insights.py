"""Phase 2 / step 8: do the planted insights hold in the generated RAW data?

Reads only data/raw/*.csv (like dbt will), allocates every cost to the product line, and checks
the story. Window: orders before 2026-11-01, to avoid end-of-window gaps (refunds, invoices).
Run:  python spec/check_insights.py     (exit code 1 if any check fails)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from products import PRODUCTS  # noqa: E402

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
CUTOFF = "2026-11-01"
MONTHS = 17                                    # Jun 2025 .. Oct 2026
COST = {p.sku: p.cost for p in PRODUCTS}
KG = {p.sku: p.weight_kg for p in PRODUCTS}
BASE = {p.name.split(" (")[0]: p.sku for p in PRODUCTS}          # campaign text -> SKU

# ---- assumptions for the action-card estimate (printed, so nobody mistakes them for facts) ----
SHIFT_EUR = 600           # ad budget moved per month
MARGINAL = 0.5            # an extra euro on mugs/gifts buys only half as many units as the average euro
NEW_THRESHOLD, KEEP = 60.0, 0.85   # planter orders between 45 and 60 EUR: share that still buys

# ---------------- load ----------------
orders = pd.read_csv(RAW / "shopify_orders.csv")
items = pd.read_csv(RAW / "shopify_order_items.csv")
refunds = pd.read_csv(RAW / "shopify_refunds.csv")
stripe = pd.read_csv(RAW / "stripe_events.csv")
carrier = pd.concat(pd.read_csv(f) for f in sorted((RAW / "carrier_invoices").glob("*.csv")))
meta = pd.read_csv(RAW / "meta_ads_daily.csv").rename(columns={"campaign_name": "campaign", "amount_spent_eur": "spend"})
goog = pd.read_csv(RAW / "google_ads_daily.csv").rename(columns={"day": "date"})
goog["spend"] = goog["cost_micros"] / 1e6
meta["channel"], goog["channel"] = "meta", "google"
ads = pd.concat([meta[["date", "campaign", "spend", "channel"]], goog[["date", "campaign", "spend", "channel"]]])

orders["local_date"] = orders["created_at"].str[:10]
orders = orders[orders["local_date"] < CUTOFF].merge(
    carrier[["reference", "amount_eur"]].rename(columns={"reference": "order_name", "amount_eur": "carrier_cost"}),
    on="order_name", how="inner")                                  # inner: only orders already invoiced
items = items[items["order_id"].isin(orders["order_id"])]
ads = ads[ads["date"] < CUTOFF].copy()
ads["sku"] = ads["campaign"].str.split(" - ").str[1].map(BASE)

# ---------------- allocate costs to order lines ----------------
st = stripe[stripe["type"] == "charge"].sort_values("created").drop_duplicates("charge_id")   # dedupe replays
st["order_id"] = pd.to_numeric(st["description"].str.extract(r"#(\d+)")[0])
fee = st.groupby("order_id")["fee_cents"].sum() / 100
orders["fee"] = orders["order_id"].map(fee).fillna(0.0)
orders["net_ship"] = orders["carrier_cost"] - orders["shipping_charged"]

L = items.merge(orders[["order_id", "subtotal", "net_ship", "fee", "utm_source", "customer_id"]], on="order_id")
L["kg"] = L["sku"].map(KG) * L["quantity"]
L["ship"] = L["net_ship"] * L["kg"] / L.groupby("order_id")["kg"].transform("sum")
L["fees"] = L["fee"] * L["line_total"] / L["subtotal"]
L["refund"] = L["line_item_id"].map(refunds.groupby("line_item_id")["amount"].sum()).fillna(0.0)
L["cogs"] = L["sku"].map(COST) * L["quantity"]
units = L.groupby("sku")["quantity"].sum()
sku_ads = ads.groupby("sku")["spend"].sum()
L["ads"] = L["sku"].map(sku_ads / units) * L["quantity"]
L["pre_ads"] = L["line_total"] - L["refund"] - L["cogs"] - L["ship"] - L["fees"]
L["profit"] = L["pre_ads"] - L["ads"]

S = L.groupby("sku").agg(units=("quantity", "sum"), revenue=("line_total", "sum"), profit=("profit", "sum"),
                         pre_ads=("pre_ads", "sum"), ads=("ads", "sum"))
S["per_unit"] = S["profit"] / S["units"]
S["margin"] = S["profit"] / S["revenue"]
S["rev_share"] = S["revenue"] / S["revenue"].sum()

print(f"window: orders before {CUTOFF} | {len(orders)} orders | {len(L)} lines\n")
print(f"{'sku':<7}{'rev share':>10}{'EUR/unit':>10}{'margin':>9}")
for sku in S.index:
    print(f"{sku:<7}{S.loc[sku, 'rev_share']:>10.1%}{S.loc[sku, 'per_unit']:>10.2f}{S.loc[sku, 'margin']:>9.1%}")


# ---------------- retention (first basket -> reorder) ----------------
def category(skus):
    s = set(skus)
    return "mug_gift" if s & {"MUG-2", "GFT-1"} else "planter" if s & {"PLT-L", "PLT-S"} else "other"


all_orders = pd.read_csv(RAW / "shopify_orders.csv")
all_items = pd.read_csv(RAW / "shopify_order_items.csv")
first = all_orders.sort_values("order_id").drop_duplicates("customer_id")
cat = all_items.groupby("order_id")["sku"].apply(category)
first = first.assign(cat=first["order_id"].map(cat))
n_orders = all_orders.groupby("customer_id").size()
first["repeat"] = first["customer_id"].map(n_orders) >= 2
ret = first.groupby("cat")["repeat"].mean()

# ---------------- channels: profit per EUR 1 of ads ----------------
ch_orders = L[L["utm_source"].isin(["meta", "google"])].groupby("utm_source")["pre_ads"].sum()
ch_spend = ads.groupby("channel")["spend"].sum()
roi = ch_orders / ch_spend

# ---------------- action card estimate ----------------
grp = lambda skus: S.loc[skus, ["units", "pre_ads", "ads"]].sum()
pl, mg = grp(["PLT-L", "PLT-S"]), grp(["MUG-2", "GFT-1"])
pl_cpu, pl_cm = pl["ads"] / pl["units"], pl["pre_ads"] / pl["units"]
mg_cpu, mg_cm = mg["ads"] / mg["units"], mg["pre_ads"] / mg["units"]
lost = (SHIFT_EUR * MONTHS / pl_cpu) * pl_cm             # contribution lost from the cut
gain = (SHIFT_EUR * MONTHS / mg_cpu * MARGINAL) * mg_cm  # contribution gained (diminishing returns)
a_shift = (gain - lost) / MONTHS                         # the euros moved cancel out
has_pl = L[L["sku"].isin(["PLT-L", "PLT-S"])]["order_id"].unique()
aff = orders[orders["order_id"].isin(has_pl) & (orders["subtotal"] >= 45) & (orders["subtotal"] < NEW_THRESHOLD)]
aff_pre = L[L["order_id"].isin(aff["order_id"])]["pre_ads"].sum()
b_thr = (KEEP * 5.90 * len(aff) - (1 - KEEP) * aff_pre) / MONTHS
est = a_shift + b_thr

# ---------------- checks ----------------
sheet = sum((p.price - p.cost) / p.price * S.loc[p.sku, "rev_share"] for p in PRODUCTS)
true_m = S["profit"].sum() / S["revenue"].sum()
checks = [
    ("Planter L is the #1 seller by revenue", S["rev_share"].idxmax() == "PLT-L"),
    ("Planter L: EUR/unit about -1.70 (-3.0..-0.5)", -3.0 <= S.loc["PLT-L", "per_unit"] <= -0.5),
    ("Planter L is the ONLY loss-making product", list(S.index[S["profit"] < 0]) == ["PLT-L"]),
    ("Mug set: EUR/unit about 13.70 (11..16)", 11 <= S.loc["MUG-2", "per_unit"] <= 16),
    ("Sheet margin ~69% (+-1)", abs(sheet - 0.69) <= 0.01),
    ("True margin ~30% (26..34%)", 0.26 <= true_m <= 0.34),
    ("Retention: planter ~9% (6..12)", 0.06 <= ret["planter"] <= 0.12),
    ("Retention: mug/gift ~31% (27..35)", 0.27 <= ret["mug_gift"] <= 0.35),
    ("Overall repeat rate ~22% (20..24)", 0.20 <= first["repeat"].mean() <= 0.24),
    ("Google returns more per EUR 1 of ads than Meta", roi["google"] > roi["meta"]),
    ("Action card estimate positive and < EUR 3,000/month", 0 < est < 3000),
]
print(f"\nsheet margin {sheet:.1%} | true contribution margin {true_m:.1%}")
print(f"repeat rate: planter {ret['planter']:.1%} | mug/gift {ret['mug_gift']:.1%} | other {ret['other']:.1%} | all {first['repeat'].mean():.1%}")
print(f"pre-ad profit per EUR 1 of ads: meta {roi['meta']:.2f} | google {roi['google']:.2f}")
print(f"\naction card (per month): shift EUR {SHIFT_EUR} ads planters -> mugs/gifts = {a_shift:+,.0f} | "
      f"planter free-shipping threshold 45 -> {NEW_THRESHOLD:.0f} = {b_thr:+,.0f} ({len(aff)/MONTHS:.0f} orders/month) | TOTAL ~{est:+,.0f}")
print(f"  assumptions: marginal efficiency {MARGINAL}, {KEEP:.0%} of affected customers still buy\n")
for label, ok in checks:
    print(f"{'OK  ' if ok else 'FAIL'} {label}")
raise SystemExit(0 if all(ok for _, ok in checks) else 1)
