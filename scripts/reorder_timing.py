"""Phase 7.2: WHEN do customers place their second order?  ALL DATA IS FICTIONAL.

Kaplan-Meier: customers who have not reordered YET still count for the days we watched them.
Run after `dbt build`:  python scripts/reorder_timing.py
"""
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

DB = Path(__file__).resolve().parents[1] / "data" / "argila.duckdb"
HORIZON = 270   # days; beyond this there are too few customers to trust the curve


def load_customers() -> pd.DataFrame:
    with duckdb.connect(str(DB), read_only=True) as con:
        return con.execute("""select first_category, days_to_second, days_observed
                              from intermediate.int_customer_repeat""").df()


def reorder_curve(df: pd.DataFrame) -> pd.Series:
    """Share of customers who have reordered by day 1..HORIZON."""
    event = df["days_to_second"].notna().to_numpy()
    # same-day reorders (day 0) count as day 1, otherwise they silently vanish
    time = df["days_to_second"].fillna(df["days_observed"]).clip(lower=1).to_numpy(dtype=int)
    days = np.arange(1, HORIZON + 1)
    at_risk = np.array([(time >= d).sum() for d in days])
    reorders = np.array([(event & (time == d)).sum() for d in days])
    hazard = np.divide(reorders, at_risk, out=np.zeros(len(days)), where=at_risk > 0)
    return pd.Series(1 - np.cumprod(1 - hazard), index=days)


def window(curve: pd.Series) -> tuple:
    """Days by which 25%, 50% and 75% of the reorders (within HORIZON) have happened."""
    total = curve.iloc[-1]
    return tuple(int(curve.index[curve >= q * total][0]) for q in (0.25, 0.50, 0.75))


if __name__ == "__main__":
    cust = load_customers()
    print(f"{'first basket':<14}{'by 90d':>8}{'by 180d':>9}{'by 270d':>9}   window 25/50/75%")
    groups = [("all", cust)] + list(cust.groupby("first_category"))
    for name, grp in groups:
        c = reorder_curve(grp)
        lo, mid, hi = window(c)
        print(f"{name:<14}{c[90]:>8.1%}{c[180]:>9.1%}{c[270]:>9.1%}   day {lo} / {mid} / {hi}")
