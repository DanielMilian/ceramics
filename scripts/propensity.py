"""Phase 7.3: does a model beat the one-line category rule?  ALL DATA IS FICTIONAL.

Split by time: train on the oldest 70% of first orders, test on the newest 30%.
Limit: some training outcomes (180 days) overlap the test period. A strict 180-day
gap would leave only about two months of training data.
Run after `dbt build`:  python scripts/propensity.py
"""
from pathlib import Path

import duckdb
import pandas as pd
from sklearn.compose import make_column_transformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

DB = Path(__file__).resolve().parents[1] / "data" / "argila.duckdb"
CATEGORICAL = ["first_category", "shipping_country", "utm_source"]
NUMERIC = ["revenue_eur", "units"]
TARGET = "repeated_180d"


def load_labelled() -> pd.DataFrame:
    with duckdb.connect(str(DB), read_only=True) as con:
        return con.execute("""
            select c.customer_id, c.first_order_date, c.first_category, c.repeated_180d,
                   o.shipping_country, o.utm_source,
                   cast(o.revenue_eur as double) as revenue_eur, cast(o.units as integer) as units
            from intermediate.int_customer_repeat c
            join marts.fct_orders o
              on o.customer_id = c.customer_id and o.customer_order_number = 1
            where c.repeated_180d is not null
            order by c.first_order_date, c.customer_id""").df()


def build_model():
    prep = make_column_transformer(
        (OneHotEncoder(handle_unknown="ignore"), CATEGORICAL),
        (StandardScaler(), NUMERIC))
    return make_pipeline(prep, LogisticRegression(max_iter=1000))


def top_rate(y: pd.Series, score: pd.Series, share: float = 0.2) -> float:
    """Repeat rate among the top-scored customers; tied scores count at their average."""
    return y.groupby(score).transform("mean").loc[score.sort_values(ascending=False).index].head(
        int(share * len(y))).mean()


if __name__ == "__main__":
    df = load_labelled()
    df[TARGET] = df[TARGET].astype(int)
    cut = df["first_order_date"].quantile(0.7)
    train, test = df[df["first_order_date"] <= cut], df[df["first_order_date"] > cut].copy()
    y = test[TARGET]

    rates = train.groupby("first_category")[TARGET].mean()
    model = build_model().fit(train[CATEGORICAL + NUMERIC], train[TARGET])
    scores = {
        "category rule": test["first_category"].map(rates),
        "logistic model": pd.Series(model.predict_proba(test[CATEGORICAL + NUMERIC])[:, 1], index=test.index),
    }

    print(f"train {len(train)} | test {len(test)} | test starts after {cut:%Y-%m-%d} | test repeat rate {y.mean():.1%}")
    print(f"{'':<16}{'AUC':>7}{'top 20%':>10}{'Brier':>8}")
    auc = {}
    for name, p in scores.items():
        auc[name] = roc_auc_score(y, p)
        print(f"{name:<16}{auc[name]:>7.3f}{top_rate(y, p):>10.1%}{brier_score_loss(y, p):>8.4f}")
    gain = auc["logistic model"] - auc["category rule"]
    print(f"model minus rule: {gain:+.3f} AUC ->", "use the model" if gain >= 0.01 else "use the simple rule")
