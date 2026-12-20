"""Phase 1 / step 3: per-unit TRUE margin per product (FICTIONAL data).

Per-unit approximation (1 unit = 1 order). The generator will do it per real order.
"""
from products import PRODUCTS

# --- assumptions ---
FREE_SHIP_OVER = 45.0
SHIP_FEE = 5.90
P_PAYS_SHIPPING = 0.75         # share of sub-45 units whose order is still under the threshold
COUNTRY_MIX = {"ES": 0.70, "FR": 0.10, "DE": 0.08, "EU": 0.12}
COUNTRY_MULT = {"ES": 1.0, "FR": 1.5, "DE": 1.6, "EU": 2.0}
BANDS_ES = [(1.0, 5.5), (2.0, 5.6), (5.0, 9.8)]   # (max_kg, EUR) Spain carrier cost
STRIPE_PCT, STRIPE_FIXED = 0.015, 0.25
UNITS_PER_ORDER = 1.2          # fixed Stripe fee is shared across units in an order
MONTH_REVENUE = 18_900.0
MONTH_ADS = 3_200.0
AD_SHARE = {                   # share of the monthly ad budget per SKU (sums to 1)
    "PLT-L": 0.29, "PLT-S": 0.07, "MUG-2": 0.08, "BWL-2": 0.09, "PLA-4": 0.08,
    "VAS-H": 0.09, "JUG-W": 0.08, "CND-1": 0.05, "TRY-S": 0.08, "GFT-1": 0.09,
}
assert abs(sum(AD_SHARE.values()) - 1) < 1e-9


def carrier_cost(kg: float) -> float:
    es = next(c for max_kg, c in BANDS_ES if kg <= max_kg)
    return es * sum(COUNTRY_MIX[k] * COUNTRY_MULT[k] for k in COUNTRY_MIX)


rows = []
for p in PRODUCTS:
    units = p.rev_share * MONTH_REVENUE / p.price
    ship_rev = SHIP_FEE * P_PAYS_SHIPPING if p.price < FREE_SHIP_OVER else 0.0
    net_ship = carrier_cost(p.weight_kg) - ship_rev
    refunds = p.refund_rate * p.price
    fees = STRIPE_PCT * p.price + STRIPE_FIXED / UNITS_PER_ORDER
    ads = AD_SHARE[p.sku] * MONTH_ADS / units
    profit = p.price - p.cost - net_ship - refunds - fees - ads
    rows.append((p, units, net_ship, refunds, fees, ads, profit))

print(f"{'product':<21}{'units':>6}{'ship':>7}{'refund':>7}{'fees':>6}{'ads':>6}{'profit':>8}{'margin':>8}")
tot_rev = tot_profit = 0.0
for p, units, ship, ref, fee, ads, profit in rows:
    tot_rev += units * p.price
    tot_profit += units * profit
    print(f"{p.name:<21}{units:>6.0f}{ship:>7.2f}{ref:>7.2f}{fee:>6.2f}{ads:>6.2f}{profit:>8.2f}{profit/p.price:>8.1%}")

print(f"\ntrue contribution margin: {tot_profit/tot_rev:.1%}  | ads/revenue: {MONTH_ADS/tot_rev:.1%}")
