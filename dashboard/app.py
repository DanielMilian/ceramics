"""Argila Studio dashboard. ALL DATA IS FICTIONAL.

Reads only data/marts/*.parquet.  Run from the repo root:  streamlit run dashboard/app.py
"""
from decimal import Decimal
from pathlib import Path

import pandas as pd
import streamlit as st
import plotly.graph_objects as go

MARTS = Path(__file__).resolve().parents[1] / "data" / "marts"


@st.cache_data
def load(name: str) -> pd.DataFrame:
    df = pd.read_parquet(MARTS / f"{name}.parquet")
    for col in df.columns:                       # DECIMAL arrives as Python objects: cast to float
        if df[col].map(lambda v: isinstance(v, Decimal)).any():
            df[col] = df[col].astype(float)
    return df


def eur(x: float) -> str:
    return f"€{x:,.0f}"


st.set_page_config(page_title="Argila Studio (fictional)", page_icon="🏺", layout="wide")
st.title("Where did my money go?")
st.warning("Demo with FICTIONAL data. Argila Studio is an invented ceramics shop.")

# mart_product_profit is already limited to the reporting window and to invoiced orders
products = load("mart_product_profit")
months = load("mart_monthly_kpis")["month"]

revenue = products["revenue_eur"].sum()
profit = products["profit_eur"].sum()
sheet_margin = 1 - products["cogs_eur"].sum() / revenue
true_margin = profit / revenue

st.caption(f"{months.min():%B %Y} to {months.max():%B %Y}")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Product sales", eur(revenue))
c2.metric("Margin your spreadsheet shows", f"{sheet_margin:.0%}")
c3.metric("Margin you really keep", f"{true_margin:.0%}")
c4.metric("What is left after all costs", eur(profit))

st.markdown(
    f"Of every **€100** you sell, your spreadsheet says you keep **€{sheet_margin * 100:.0f}**. "
    f"After refunds, shipping, card fees and ads, you keep **€{true_margin * 100:.0f}**."
)


# ---------------- monthly trend ----------------
monthly = load("mart_monthly_kpis").sort_values("month")

st.subheader("Are sales growing?")
fig = go.Figure(go.Bar(x=monthly["month"], y=monthly["revenue_eur"], hovertemplate="%{x|%b %Y}: €%{y:,.0f}<extra></extra>"))
fig.update_layout(yaxis_tickprefix="€", yaxis_tickformat=",.0f", height=320, margin=dict(t=10, b=10))
st.plotly_chart(fig)

# compare like with like: June-October of each year (December would distort it)
by_month = monthly.set_index("month")["revenue_eur"]
last_year = by_month.loc["2025-06-01":"2025-10-01"].sum()
this_year = by_month.loc["2026-06-01":"2026-10-01"].sum()
st.markdown(f"June to October, 2026 against 2025: **{this_year / last_year - 1:+.0%}**. December is your peak month.")

st.subheader("What margin do you really keep?")
fig = go.Figure()
for col, label in [("sheet_margin_pct", "Spreadsheet says"), ("true_margin_pct", "You really keep")]:
    fig.add_scatter(x=monthly["month"], y=monthly[col], name=label, mode="lines+markers",
                    hovertemplate="%{x|%b %Y}: %{y:.0%}<extra>" + label + "</extra>")
fig.update_layout(yaxis_tickformat=".0%", yaxis_rangemode="tozero", height=320, margin=dict(t=10, b=10),
                  legend=dict(orientation="h", y=1.15))
st.plotly_chart(fig)


# ---------------- profit per product ----------------
st.subheader("Which products make money?")
by_product = products.sort_values("profit_per_unit_eur", ascending=False)   # worst ends up at the bottom
fig = go.Figure(go.Bar(
    x=by_product["profit_per_unit_eur"], y=by_product["title"], orientation="h",
    marker_color=["#d62728" if loss else "#9e9e9e" for loss in by_product["is_loss_making"]],
    text=[f"€{v:,.2f}" for v in by_product["profit_per_unit_eur"]], textposition="auto",
    hovertemplate="%{y}: €%{x:,.2f} per unit<extra></extra>"))
fig.update_layout(xaxis_title="Profit per unit sold", xaxis_tickprefix="€", yaxis_autorange="reversed",
                  height=420, margin=dict(t=10, b=10))
st.plotly_chart(fig)

worst = by_product.iloc[-1]
rank = int((products["revenue_eur"] > worst["revenue_eur"]).sum()) + 1
if worst["is_loss_making"]:
    st.error(f"**{worst['title']}** is your number {rank} product by sales ({worst['revenue_share']:.0%}), "
             f"and you lose **€{-worst['profit_per_unit_eur']:.2f}** on every one you sell.")

    steps = {"Sale price": "revenue_eur", "Refunds": "refund_eur", "Product cost": "cogs_eur",
             "Shipping": "ship_eur", "Card fees": "fee_eur", "Ads": "ads_eur"}
    values = [worst[c] / worst["units"] * (1 if c == "revenue_eur" else -1) for c in steps.values()]
    values.append(worst["profit_eur"] / worst["units"])
    fig = go.Figure(go.Waterfall(
        x=[*steps, "What is left"], y=values, measure=["absolute"] + ["relative"] * 5 + ["total"],
        text=[f"{'-' if v < 0 else ''}€{abs(v):.2f}" for v in values], textposition="outside",
        decreasing=dict(marker_color="#d62728"), totals=dict(marker_color="#555555"), hoverinfo="skip"))
    fig.update_layout(title="Where the money goes, per unit", yaxis_tickprefix="€", height=380,
                      margin=dict(t=50, b=10))
    st.plotly_chart(fig)
