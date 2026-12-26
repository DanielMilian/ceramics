"""Argila Studio fake data generator -- ALL DATA IS FICTIONAL.

Step 2.1: calendar + daily order volume (seasonality).
Step 2.2: customers + orders + baskets (who buys what, when).
"""
import heapq
import sys
from collections import Counter
from datetime import date, timedelta, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "spec"))
from products import AD_PCT_OF_REVENUE, AD_SHARE, CHANNEL_SHARE, PRODUCTS  # noqa: E402

SEED = 42
START, END = date(2025, 6, 1), date(2026, 11, 30)
ORDERS_PER_MONTH = 450
MONTH_MULT = {12: 2.0, 4: 1.5, 8: 0.6}               # Christmas, Sant Jordi, August
WEEKDAY_MULT = [1.0, 1.0, 1.0, 1.0, 1.0, 1.1, 1.2]   # Mon..Sun

# One independent random stream per table: adding a draw to one table
# never changes the data of the others (reproducibility).
STREAMS = ["calendar", "customers", "orders", "refunds", "payments", "costs", "ads", "carrier", "export"]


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

# ---------- step 2.3: Shopify-style raw CSVs ----------
RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"
TZ = ZoneInfo("Europe/Madrid")
EU_OTHER = ["IT", "NL", "PT", "BE", "AT", "IE", "PL"]   # real countries behind the "EU" group
FREE_SHIP_OVER, SHIP_FEE = 45.0, 5.90
# order-hour weights, 00..23 (evening peak; 02-03h = 0 on purpose: avoids DST edge cases)
HOUR_W = np.array([0.8, 0.4, 0, 0, 0.2, 0.3, 0.8, 1.5, 2.5, 3.5, 4, 4.2,
                   4.5, 4.5, 4, 3.5, 3.5, 3.8, 4.2, 5, 5.5, 5.5, 4.5, 2.5])

SOURCES = ["meta", "google", "organic", "direct", "email"]
SOURCE_P = {   # acquisition channel of an order: first orders depend on what is in the basket
    "planter":  [0.45, 0.15, 0.25, 0.15, 0.00],
    "mug_gift": [0.15, 0.40, 0.30, 0.15, 0.00],
    "other":    [0.30, 0.25, 0.25, 0.20, 0.00],
    "repeat":   [0.05, 0.05, 0.00, 0.50, 0.40],
}


def pick_source(is_first, category, u):
    cum = np.cumsum(SOURCE_P[category if is_first else "repeat"])
    return SOURCES[min(int(np.searchsorted(cum, u, side="right")), len(SOURCES) - 1)]

def export_raw(customers, orders, rng, out_dir=RAW_DIR):
    out_dir.mkdir(parents=True, exist_ok=True)
    by_sku = {p.sku: p for p in PRODUCTS}

    cust = customers.copy()
    cust["country"] = cust["country"].astype(str)
    eu = cust["country"] == "EU"
    cust.loc[eu, "country"] = rng.choice(EU_OTHER, size=int(eu.sum()))
    cust["email"] = "customer" + cust["customer_id"].astype(str) + "@example.com"
    country_of = cust.set_index("customer_id")["country"]

    n = len(orders)
    hours = rng.choice(24, size=n, p=HOUR_W / HOUR_W.sum())
    mins, secs = rng.integers(0, 60, size=n), rng.integers(0, 60, size=n)
    u = rng.random(n)
    order_rows, item_rows, line_no = [], [], 1
    for i, o in enumerate(orders.itertuples()):
        d = o.order_date
        ts = datetime(d.year, d.month, d.day, int(hours[i]), int(mins[i]), int(secs[i]), tzinfo=TZ)
        subtotal = 0.0
        for sku, qty in sorted(Counter(o.skus).items()):
            p = by_sku[sku]
            line_total = round(p.price * qty, 2)
            subtotal += line_total
            item_rows.append({"line_item_id": line_no, "order_id": o.order_id, "sku": sku,
                              "title": p.name, "quantity": qty, "unit_price": p.price,
                              "line_total": line_total})
            line_no += 1
        subtotal = round(subtotal, 2)
        shipping = 0.0 if subtotal >= FREE_SHIP_OVER else SHIP_FEE
        order_rows.append({"order_id": o.order_id, "order_name": f"#{o.order_id}",
                           "customer_id": o.customer_id, "created_at": ts.isoformat(),
                           "shipping_country": country_of[o.customer_id], "currency": "EUR",
                           "subtotal": subtotal, "shipping_charged": shipping,
                           "total": round(subtotal + shipping, 2),
                           "utm_source": pick_source(o.is_first_order, basket_category(o.skus), u[i])}) 

    orders_df, items_df = pd.DataFrame(order_rows), pd.DataFrame(item_rows)
    cust[["customer_id", "email", "country", "first_order_date"]].rename(
        columns={"first_order_date": "created_date"}).to_csv(out_dir / "shopify_customers.csv", index=False)
    orders_df.to_csv(out_dir / "shopify_orders.csv", index=False)
    items_df.to_csv(out_dir / "shopify_order_items.csv", index=False)
    print(f"wrote {out_dir}/: customers {len(cust)}, orders {len(orders_df)}, order_items {len(items_df)}")
    print(f"merchandise EUR {orders_df['subtotal'].sum():,.0f} | shipping charged EUR {orders_df['shipping_charged'].sum():,.0f}"
          f" | free-shipping orders {(orders_df['shipping_charged'] == 0).mean():.0%}")
    print("orders by source:", orders_df["utm_source"].value_counts(normalize=True).round(2).to_dict())
    return orders_df, items_df

# ---------- step 2.4: Shopify refunds ----------
EXPORT_CUTOFF = pd.Timestamp(END.year, END.month, END.day, 23, 59, 59, tz=TZ.key)  # "as of" date of the export
FRAGILE = {"PLT-L", "PLT-S", "PLA-4", "VAS-H", "JUG-W", "TRY-S"}


def export_refunds(orders_df, items_df, rng, out_dir=RAW_DIR):
    rate = {p.sku: p.refund_rate for p in PRODUCTS}
    it = items_df.merge(orders_df[["order_id", "created_at"]], on="order_id")
    # each unit in a line is refunded independently with the product's refund rate
    it["refunded_qty"] = rng.binomial(it["quantity"].to_numpy(), it["sku"].map(rate).to_numpy())
    ref = it[it["refunded_qty"] > 0].copy()

    delay = pd.to_timedelta(rng.integers(3 * 86400, 21 * 86400, size=len(ref)), unit="s")
    ref["ts"] = pd.to_datetime(ref["created_at"], utc=True).dt.tz_convert(TZ.key) + delay
    n_total = len(ref)
    ref = ref[ref["ts"] <= EXPORT_CUTOFF].copy()          # refunds after the export date don't exist yet
    n_late = n_total - len(ref)

    u, fragile = rng.random(len(ref)), ref["sku"].isin(FRAGILE).to_numpy()
    ref["reason"] = np.where(u < np.where(fragile, 0.85, 0.40), "damaged_in_transit",
                    np.where(u < np.where(fragile, 0.95, 0.80), "changed_mind", "not_as_described"))
    ref["amount"] = (ref["refunded_qty"] * ref["unit_price"]).round(2)
    ref = ref.sort_values("ts").reset_index(drop=True)
    ref["refund_id"] = ref.index + 1
    ref["created_at"] = [t.isoformat() for t in ref["ts"]]
    out = ref.drop(columns="quantity").rename(columns={"refunded_qty": "quantity"})[
        ["refund_id", "order_id", "line_item_id", "sku", "quantity", "amount", "reason", "created_at"]]
    out.to_csv(out_dir / "shopify_refunds.csv", index=False)

    sold = items_df.groupby("sku")["quantity"].sum()
    got = out.groupby("sku")["quantity"].sum().reindex(sold.index).fillna(0)
    print(f"wrote shopify_refunds.csv: {len(out)} refunds, EUR {out['amount'].sum():,.0f} "
          f"= {out['amount'].sum() / orders_df['subtotal'].sum():.1%} of merchandise "
          f"({n_late} dropped: after export date)")
    print("unit refund rate by product (target in brackets):")
    for p in PRODUCTS:
        print(f"  {p.sku:<6}{got[p.sku] / sold[p.sku]:>6.1%}  [{p.refund_rate:.0%}]")
    return out

# ---------- step 2.5: Stripe export ----------
STRIPE_PCT, STRIPE_FIXED_CENTS = 0.015, 25
P_NO_PAYMENT = 0.003       # orders paid outside Stripe (bank transfer...) -> order without charge
P_DUPLICATE = 0.01         # webhook replays: same charge_id, NEW event_id, a few seconds later
N_ORPHAN_CHARGES = 15      # charges with no Shopify order (manual charges, deleted orders)
ALNUM = np.array(list("abcdefghijklmnopqrstuvwxyz0123456789"))


def fake_ids(rng, prefix, n):
    chars = ALNUM[rng.integers(0, len(ALNUM), size=(n, 24))]
    return [prefix + "".join(row) for row in chars]


def export_stripe(orders_df, refunds_df, rng, out_dir=RAW_DIR):
    pay = orders_df[rng.random(len(orders_df)) >= P_NO_PAYMENT].reset_index(drop=True)
    n_unpaid = len(orders_df) - len(pay)

    # charges: paid a few seconds after the order; Stripe works in UTC and in CENTS
    created = pd.to_datetime(pay["created_at"], utc=True) + pd.to_timedelta(rng.integers(5, 90, size=len(pay)), unit="s")
    amount = (pay["total"] * 100).round().astype(int)
    charges = pd.DataFrame({"charge_id": fake_ids(rng, "ch_", len(pay)), "type": "charge", "created": created,
                            "amount_cents": amount,
                            "fee_cents": (amount * STRIPE_PCT + STRIPE_FIXED_CENTS).round().astype(int),
                            "description": "Order " + pay["order_name"]})

    # orphan charges: no matching Shopify order (10 with an unknown order number, 5 with no description)
    span = int((pd.Timestamp(END, tz="UTC") - pd.Timestamp(START, tz="UTC")).total_seconds())
    o_amount = rng.integers(2000, 12000, size=N_ORPHAN_CHARGES)
    orphans = pd.DataFrame({
        "charge_id": fake_ids(rng, "ch_", N_ORPHAN_CHARGES), "type": "charge",
        "created": pd.Timestamp(START, tz="UTC") + pd.to_timedelta(rng.integers(0, span, size=N_ORPHAN_CHARGES), unit="s"),
        "amount_cents": o_amount,
        "fee_cents": (o_amount * STRIPE_PCT + STRIPE_FIXED_CENTS).round().astype(int),
        "description": [f"Order #{99000 + i}" for i in range(10)] + [None] * 5})

    # refunds: only for orders that were paid through Stripe
    cid = dict(zip(pay["order_id"], charges["charge_id"]))
    r = refunds_df[refunds_df["order_id"].isin(list(cid))]
    refund_rows = pd.DataFrame({"charge_id": r["order_id"].map(cid).to_numpy(), "type": "refund",
                                "created": pd.to_datetime(r["created_at"], utc=True).to_numpy(),
                                "amount_cents": -(r["amount"] * 100).round().astype(int).to_numpy(),
                                "fee_cents": 0,
                                "description": ("Refund order #" + r["order_id"].astype(str)).to_numpy()})

    # duplicate events (webhook replays) of ~1% of charges
    dup = charges.iloc[np.flatnonzero(rng.random(len(charges)) < P_DUPLICATE)].copy()
    dup["created"] = dup["created"] + pd.to_timedelta(rng.integers(1, 30, size=len(dup)), unit="s")

    ev = pd.concat([charges, orphans, refund_rows, dup], ignore_index=True)
    ev["created"] = pd.to_datetime(ev["created"], utc=True)
    ev = ev.sort_values("created").reset_index(drop=True)
    ev.insert(0, "event_id", fake_ids(rng, "evt_", len(ev)))
    ev["net_cents"] = ev["amount_cents"] - ev["fee_cents"]
    ev["currency"], ev["status"] = "eur", "succeeded"
    ev["created"] = ev["created"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    ev.to_csv(out_dir / "stripe_events.csv", index=False)

    ch = ev[ev["type"] == "charge"]
    print(f"wrote stripe_events.csv: {len(ev)} rows ({(ev['type'] == 'charge').sum()} charge events, "
          f"{(ev['type'] == 'refund').sum()} refund events)")
    print(f"planted: {len(dup)} duplicate events | {n_unpaid} orders with no charge | {N_ORPHAN_CHARGES} charges with no order")
    print(f"fees: EUR {ev['fee_cents'].sum() / 100:,.0f} = {ev['fee_cents'].sum() / ch['amount_cents'].sum():.1%} of charged "
          f"(duplicates included)")
    month_local = pay["created_at"].str[:7].to_numpy()
    month_utc = charges["created"].dt.strftime("%Y-%m").to_numpy()
    print(f"charges booked in a different month in UTC than in Madrid: {(month_local != month_utc).sum()}")
    return ev

# ---------- step 2.6: COGS sheet + ad platforms ----------
# What Marta's hand-kept sheet says. The 3 planted problems: a missing cost, an extra-zero typo,
# and a decimal COMMA stored as text. Also: names are typed by hand, and nothing was updated in 2025.
SHEET_NAME = {"MUG-2": "taza esmaltada (x2)", "VAS-H": "Jarron Alto "}   # lowercase / trailing space
SHEET_COST = {"PLA-4": "", "JUG-W": "110", "BWL-2": "8,5"}
SHEET_NOTE = {"PLA-4": "pending new quote"}
SHEET_UPDATED = ["2025-01-14", "2025-01-14", "2025-02-03", "2025-02-03", "2025-02-20",
                 "2025-02-20", "2025-03-09", "2025-03-09", "2025-03-30", "2025-03-30"]
CPM_EUR = {"meta": 9.0, "google": 6.0}      # cost per 1000 impressions
CTR = {"meta": 0.012, "google": 0.040}


def export_cogs_sheet(out_dir=RAW_DIR):
    rows = [{"product": SHEET_NAME.get(p.sku, p.name),
             "unit_cost_eur": SHEET_COST.get(p.sku, f"{p.cost:g}"),
             "last_updated": SHEET_UPDATED[i], "notes": SHEET_NOTE.get(p.sku, "")}
            for i, p in enumerate(PRODUCTS)]
    pd.DataFrame(rows).to_csv(out_dir / "gsheet_product_costs.csv", index=False)
    print(f"wrote gsheet_product_costs.csv: {len(rows)} products (3 with a missing/typo'd cost)")


def export_ads(orders_df, rng, out_dir=RAW_DIR):
    local = pd.to_datetime(orders_df["created_at"].str[:10])               # Madrid order date
    days = pd.date_range(START, END, freq="D")
    n_orders = local.value_counts().reindex(days, fill_value=0).to_numpy()
    revenue_m = orders_df.groupby(local.dt.to_period("M"))["subtotal"].sum()
    budget_m = revenue_m * AD_PCT_OF_REVENUE                              # monthly ad budget

    parts = []
    for ch in CHANNEL_SHARE:
        for p in PRODUCTS:   # one campaign per product and channel; names carry no SKU
            w = (n_orders + 1) * rng.lognormal(0, 0.25, size=len(days))   # spend follows demand, with noise
            parts.append(pd.DataFrame({"date": days, "channel": ch, "sku": p.sku,
                                       "campaign": p.name.split(" (")[0], "w": w}))
    ad = pd.concat(parts, ignore_index=True)
    ad["month"] = ad["date"].dt.to_period("M")
    ad["w"] = ad["w"] / ad.groupby(["month", "sku", "channel"])["w"].transform("sum")
    ad["spend"] = (ad["month"].map(budget_m) * ad["channel"].map(CHANNEL_SHARE)
                   * ad["sku"].map(AD_SHARE) * ad["w"])
    ad["impressions"] = (ad["spend"] / ad["channel"].map(CPM_EUR) * 1000
                         * rng.lognormal(0, 0.1, size=len(ad))).round().astype(int)
    ad["clicks"] = rng.binomial(ad["impressions"].to_numpy(), ad["channel"].map(CTR).to_numpy())
    ad["date"] = ad["date"].dt.strftime("%Y-%m-%d")

    meta = ad[ad["channel"] == "meta"].sort_values(["date", "campaign"])
    pd.DataFrame({"date": meta["date"], "campaign_name": "Prospecting - " + meta["campaign"],
                  "amount_spent_eur": meta["spend"].round(2), "impressions": meta["impressions"],
                  "link_clicks": meta["clicks"]}).to_csv(out_dir / "meta_ads_daily.csv", index=False)
    goog = ad[ad["channel"] == "google"].sort_values(["date", "campaign"])
    pd.DataFrame({"day": goog["date"], "campaign": "Shopping - " + goog["campaign"],
                  "cost_micros": (goog["spend"] * 1e6).round().astype("int64"), "impressions": goog["impressions"],
                  "clicks": goog["clicks"]}).to_csv(out_dir / "google_ads_daily.csv", index=False)

    total = ad["spend"].sum()
    by_m = ad.groupby("month")["spend"].sum()
    print(f"wrote meta_ads_daily.csv + google_ads_daily.csv: {len(meta)} + {len(goog)} rows")
    print(f"ad spend EUR {total:,.0f} = {total / orders_df['subtotal'].sum():.1%} of merchandise | "
          f"meta {ad[ad['channel'] == 'meta']['spend'].sum() / total:.0%} / google {ad[ad['channel'] == 'google']['spend'].sum() / total:.0%}")
    print(f"monthly ad spend: avg EUR {by_m.mean():,.0f} | Aug 2025 EUR {by_m[pd.Period('2025-08')]:,.0f} | "
          f"Dec 2025 EUR {by_m[pd.Period('2025-12')]:,.0f}")

# ---------- step 2.7: carrier invoices ----------
COUNTRY_MULT = {"ES": 1.0, "FR": 1.5, "DE": 1.6}          # every other country: 2.0
BANDS_ES = [(1.0, 5.5), (2.0, 5.6), (5.0, 9.8), (10.0, 14.0), (25.0, 22.0)]   # (max_kg, EUR), Spain base cost


def carrier_base(kg):
    return next(cost for max_kg, cost in BANDS_ES if kg <= max_kg)


def export_carrier_invoices(orders_df, items_df, rng, out_dir=RAW_DIR):
    inv_dir = out_dir / "carrier_invoices"
    inv_dir.mkdir(exist_ok=True)
    for f in inv_dir.glob("*.csv"):
        f.unlink()                                          # no stale files from earlier runs

    weight = {p.sku: p.weight_kg for p in PRODUCTS}
    kg = (items_df["sku"].map(weight) * items_df["quantity"]).groupby(items_df["order_id"]).sum()
    s = orders_df[["order_id", "order_name", "shipping_country", "shipping_charged", "created_at"]].copy()
    s["kg"] = s["order_id"].map(kg)

    # shipped the next day; weekends roll to Monday. Shipments after the export date aren't invoiced yet
    ship = pd.to_datetime(s["created_at"].str[:10]) + pd.Timedelta(days=1)
    s["ship_date"] = ship + pd.to_timedelta(np.where(ship.dt.day_of_week == 5, 2, np.where(ship.dt.day_of_week == 6, 1, 0)), unit="D")
    n_all = len(s)
    s = s[s["ship_date"] <= pd.Timestamp(END)].copy()
    s["invoice_month"] = s["ship_date"].dt.strftime("%Y-%m")
    s["carrier"] = np.where((s["shipping_country"] == "ES") & (s["kg"] <= 2.0), "correos", "seur")

    fuel = {(c, m): rng.uniform(0, 0.06) for c in ("correos", "seur")
            for m in pd.period_range(START, END, freq="M").strftime("%Y-%m")}   # monthly fuel surcharge
    base = s["kg"].map(carrier_base) * s["shipping_country"].map(COUNTRY_MULT).fillna(2.0)
    surcharge = 1 + pd.Series([fuel[k] for k in zip(s["carrier"], s["invoice_month"])], index=s.index)
    s["amount_eur"] = (base * surcharge * rng.lognormal(0, 0.03, size=len(s))).round(2)
    s["billed_weight_kg"] = np.ceil(s["kg"] * 2) / 2
    digits = rng.integers(10**11, 10**12, size=len(s))
    s["tracking_number"] = np.where(s["carrier"] == "correos", "PQ", "SR") + pd.Series(digits, index=s.index).astype(str)
    assert s["tracking_number"].is_unique

    s["ship_date"] = s["ship_date"].dt.strftime("%Y-%m-%d")
    out = s.rename(columns={"order_name": "reference", "shipping_country": "destination_country"})[
        ["carrier", "invoice_month", "tracking_number", "ship_date", "reference",
         "destination_country", "billed_weight_kg", "amount_eur"]]
    n_files = 0
    for (carrier, month), grp in out.groupby(["carrier", "invoice_month"]):
        grp.to_csv(inv_dir / f"{carrier}_{month}.csv", index=False)
        n_files += 1

    cost, charged = s["amount_eur"].sum(), s["shipping_charged"].sum()
    merch = orders_df.loc[orders_df["order_id"].isin(s["order_id"]), "subtotal"].sum()
    print(f"wrote carrier_invoices/: {n_files} files, {len(out)} shipments ({n_all - len(out)} orders not invoiced yet)")
    print(f"carrier cost EUR {cost:,.0f} | charged to customers EUR {charged:,.0f} | "
          f"net shipping EUR {cost - charged:,.0f} = {(cost - charged) / merch:.1%} of merchandise")
    print("shipments by carrier:", out["carrier"].value_counts().to_dict())
    return out

if __name__ == "__main__":
    rngs = make_rngs(SEED)
    daily = daily_orders(rngs["calendar"])
    customers, orders = simulate(daily, rngs["customers"], rngs["orders"])
    if "--report" in sys.argv:
        report_22(customers, orders)
    orders_df, items_df = export_raw(customers, orders, rngs["export"])
    refunds_df = export_refunds(orders_df, items_df, rngs["refunds"])
    export_stripe(orders_df, refunds_df, rngs["payments"])
    export_cogs_sheet()
    export_ads(orders_df, rngs["ads"])
    export_carrier_invoices(orders_df, items_df, rngs["carrier"])
