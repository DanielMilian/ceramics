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
