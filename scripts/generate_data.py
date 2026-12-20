"""Argila Studio fake data generator -- ALL DATA IS FICTIONAL.

Step 2.1: calendar + daily order volume (seasonality).
Step 2.2: customers + orders + baskets (who buys what, when).
"""
import heapq
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "spec"))
from products import PRODUCTS  # noqa: E402

SEED = 42
START, END = date(2025, 6, 1), date(2026, 11, 30)
ORDERS_PER_MONTH = 450
MONTH_MULT = {12: 2.0, 4: 1.5, 8: 0.6}               # Christmas, Sant Jordi, August
WEEKDAY_MULT = [1.0, 1.0, 1.0, 1.0, 1.0, 1.1, 1.2]   # Mon..Sun

# One independent random stream per table: adding a draw to one table
# never changes the data of the others (reproducibility).
STREAMS = ["calendar", "customers", "orders", "refunds", "payments", "costs", "ads", "carrier"]


def make_rngs(seed: int) -> dict:
    children = np.random.SeedSequence(seed).spawn(len(STREAMS))
    return {name: np.random.default_rng(c) for name, c in zip(STREAMS, children)}


def daily_orders(rng) -> pd.DataFrame:
    days = pd.date_range(START, END, freq="D")
    mult = np.array([MONTH_MULT.get(d.month, 1.0) * WEEKDAY_MULT[d.weekday()] for d in days])
    n_months = (END.year - START.year) * 12 + END.month - START.month + 1
    lam = mult / mult.sum() * ORDERS_PER_MONTH * n_months   # expected orders per day
    return pd.DataFrame({"date": days, "n_orders": rng.poisson(lam)})


# ---------- step 2.2: customers, orders, baskets ----------
COUNTRIES = {"ES": 0.70, "FR": 0.10, "DE": 0.08, "EU": 0.12}   # EU = other EU countries
BASKET_SIZE_P = {1: 0.68, 2: 0.23, 3: 0.09}                    # units per order
MUG_GIFT = {"MUG-2", "GFT-1"}
PLANTERS = {"PLT-L", "PLT-S"}
# Underlying reorder probability by FIRST-basket category (tuned so the OBSERVED
# rates over the 18-month window land near 9% / 31% / ~25%).
REORDER_P = {"planter": 0.112, "mug_gift": 0.37, "other": 0.29}
EXTRA_ORDERS_MEAN = 0.7        # repeaters make 1 + Poisson(0.7) extra orders
GAP_MEDIAN_DAYS, GAP_SIGMA = 70, 0.6

SKUS = [p.sku for p in PRODUCTS]
_w = np.array([p.rev_share / p.price for p in PRODUCTS])   # revenue share -> UNIT share
UNIT_P = _w / _w.sum()


def basket_category(skus) -> str:
    s = set(skus)
    if s & MUG_GIFT:
        return "mug_gift"
    if s & PLANTERS:
        return "planter"
    return "other"


def draw_basket(rng) -> list:
    n = rng.choice(list(BASKET_SIZE_P), p=list(BASKET_SIZE_P.values()))
    return sorted(rng.choice(SKUS, size=n, p=UNIT_P).tolist())


def simulate(daily: pd.DataFrame, rng_c, rng_o):
    """Fill each day's order slots: due repeat customers first, new customers for the rest."""
    countries, c_p = list(COUNTRIES), list(COUNTRIES.values())
    customers, orders, heap = [], [], []   # heap: (due_ordinal, customer_id, orders_left)
    next_order_no = 1001

    def add_order(cid, d, is_first, basket):
        nonlocal next_order_no
        orders.append({"order_id": next_order_no, "customer_id": cid, "order_date": d,
                       "is_first_order": is_first, "skus": basket})
        next_order_no += 1

    for row in daily.itertuples():
        d, slots = row.date.date(), row.n_orders
        while slots > 0 and heap and heap[0][0] <= d.toordinal():
            _, cid, left = heapq.heappop(heap)
            add_order(cid, d, False, draw_basket(rng_o))
            slots -= 1
            if left > 1:
                gap = max(14, int(rng_c.lognormal(np.log(GAP_MEDIAN_DAYS), GAP_SIGMA)))
                heapq.heappush(heap, ((d + timedelta(days=gap)).toordinal(), cid, left - 1))
        for _ in range(slots):
            cid = len(customers) + 1
            basket = draw_basket(rng_o)
            country = rng_c.choice(countries, p=c_p)
            customers.append({"customer_id": cid, "country": country, "first_order_date": d,
                              "first_basket": basket, "first_category": basket_category(basket)})
            add_order(cid, d, True, basket)
            if rng_c.random() < REORDER_P[basket_category(basket)]:
                left = 1 + rng_c.poisson(EXTRA_ORDERS_MEAN)
                gap = max(14, int(rng_c.lognormal(np.log(GAP_MEDIAN_DAYS), GAP_SIGMA)))
                heapq.heappush(heap, ((d + timedelta(days=gap)).toordinal(), cid, left))
    return pd.DataFrame(customers), pd.DataFrame(orders)


def report_22(customers, orders):
    price = {p.sku: p.price for p in PRODUCTS}
    n_ord = orders.groupby("customer_id").size()
    customers = customers.assign(repeat=customers["customer_id"].map(n_ord) >= 2)
    orders = orders.assign(units=orders["skus"].map(len),
                           value=orders["skus"].map(lambda s: sum(price[x] for x in s)))
    print(f"orders: {len(orders)} | customers: {len(customers)} | orders/customer: {len(orders)/len(customers):.2f}")
    print(f"units/order: {orders['units'].mean():.2f} | AOV (merchandise): EUR {orders['value'].mean():.1f}")
    print(f"revenue/month: EUR {orders['value'].sum()/18:,.0f}")
    print(f"\nrepeat-customer rate: {customers['repeat'].mean():.1%}   (target ~22%)")
    print((customers.groupby("first_category")["repeat"].agg(["mean", "size"])
           .rename(columns={"mean": "repeat_rate", "size": "customers"}).round(3)).to_string())
    print("\nrevenue share by product (target in brackets):")
    rev = pd.Series([price[s] for sk in orders["skus"] for s in sk], index=[s for sk in orders["skus"] for s in sk])
    share = rev.groupby(level=0).sum() / rev.sum()
    for p in PRODUCTS:
        print(f"  {p.sku:<6}{share[p.sku]:>6.1%}  [{p.rev_share:.0%}]")
    print("\ncountry mix:", {str(k): round(float(v), 3) for k, v in customers["country"].value_counts(normalize=True).items()})


if __name__ == "__main__":
    rngs = make_rngs(SEED)
    daily = daily_orders(rngs["calendar"])
    customers, orders = simulate(daily, rngs["customers"], rngs["orders"])
    report_22(customers, orders)
