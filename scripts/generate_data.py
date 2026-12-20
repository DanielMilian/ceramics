"""Argila Studio fake data generator -- ALL DATA IS FICTIONAL.

Step 2.1: calendar + daily order volume (seasonality). Later steps add tables.
"""
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "spec"))
from products import PRODUCTS  # noqa: E402,F401  (used from step 2.2)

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


if __name__ == "__main__":
    rngs = make_rngs(SEED)
    daily = daily_orders(rngs["calendar"])
    monthly = daily.groupby(daily["date"].dt.to_period("M"))["n_orders"].sum()
    print(monthly.to_string())
    print(f"\ntotal orders: {monthly.sum()}  | avg/month: {monthly.mean():.0f}")
