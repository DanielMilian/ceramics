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


# ---------------- repeat customers ----------------
st.subheader("Do customers come back?")
ret = load("mart_customer_retention")
GROUPS = {"mug_gift": "Mug or gift set", "other": "Other products", "planter": "Planter"}
totals = ret.groupby("first_category")[["customers", "repeat_customers"]].sum().loc[list(GROUPS)]
rate = totals["repeat_customers"] / totals["customers"]
overall = totals["repeat_customers"].sum() / totals["customers"].sum()

fig = go.Figure(go.Bar(x=[GROUPS[g] for g in rate.index], y=rate, text=[f"{v:.0%}" for v in rate],
                       textposition="outside", hoverinfo="skip",
                       marker_color=["#2ca02c", "#9e9e9e", "#d62728"]))
fig.update_layout(xaxis_title="What was in the first order", yaxis_tickformat=".0%",
                  yaxis_range=[0, rate.max() * 1.2], height=340, margin=dict(t=10, b=10))
st.plotly_chart(fig)
st.markdown(f"Overall, **{overall:.0%}** of customers ordered again. After a mug or gift set it is "
            f"**{rate['mug_gift']:.0%}**, after a planter only **{rate['planter']:.0%}**.")

# ---------------- reminder list ----------------
st.subheader("Who should get a reminder this week?")
summary = load("mart_email_summary")
emails = load("mart_email_list").sort_values(["chance", "customer_id"], ascending=[False, True])
emails["first_basket"] = emails["first_category"].map(GROUPS)
emails["chance_pct"] = emails["chance"] * 100
week = emails[emails["new_this_week"]]
start, end_day = summary["window_start_day"].iloc[0], summary["window_end_day"].iloc[0]

c1, c2 = st.columns(2)
c1.metric("New this week", f"{len(week):,}")
c2.metric("Still in the reminder window", f"{len(emails):,}")
st.markdown(f"Customers who ordered once, **{start} to {end_day} days ago**. Start at the top: "
            "they are the most likely to order again.")

COLUMNS = ["customer_id", "first_basket", "first_order_date", "days_since_order", "chance_pct"]
st.dataframe(week[COLUMNS], hide_index=True, height=300, column_config={
    "customer_id": st.column_config.NumberColumn("Customer", format="%d"),
    "first_basket": "First order",
    "first_order_date": st.column_config.DateColumn("Ordered on", format="D MMM YYYY"),
    "days_since_order": "Days ago",
    "chance_pct": st.column_config.NumberColumn("Chance they order again", format="%.0f%%"),
})
st.download_button(f"Download all {len(emails)} (CSV)", emails[COLUMNS].to_csv(index=False),
                   "reminder_list.csv", "text/csv")
st.caption(f"Data as of {summary['as_of_date'].iloc[0]:%d %B %Y}. The chance depends on what was in the "
           "first order; a machine learning model was tested and did not do better than this simple rule. "
           "Whether a reminder email adds sales has not been measured.")

# ---------------- ads by channel ----------------
st.subheader("What does €1 of ads bring back?")
ch = load("mart_channel_roi").groupby("channel")[["profit_before_ads_eur", "ad_spend_eur"]].sum()
back = ch["profit_before_ads_eur"] / ch["ad_spend_eur"]
for col, channel in zip(st.columns(len(back)), back.index):
    col.metric(f"{channel.title()} Ads", f"€{back[channel]:.2f}",
               help=f"Spend: {eur(ch.loc[channel, 'ad_spend_eur'])}")
    col.caption("Earns back more than it costs" if back[channel] >= 1 else "Earns back less than it costs")
st.caption("Profit before ads from orders tagged with each channel, divided by its ad spend. "
           "Tagging shows where an order came from, not that the ad caused it.")


# ---------------- action card ----------------
st.subheader("What to do next")
card = load("mart_action_card").iloc[0]
with st.container(border=True):
    st.metric("Estimated extra profit per month", f"about +€{round(card['total_gain_eur'], -2):,.0f}")
    st.markdown(
        f"1. Move **€{card['ad_shift_eur']:,.0f} a month** of ads from planters to mugs and gift sets "
        f"(about +€{card['ad_shift_gain_eur']:,.0f}).\n"
        f"2. Raise free shipping on planter orders from **€{card['old_free_shipping_eur']:.0f}** to "
        f"**€{card['new_free_shipping_eur']:.0f}** (about +€{card['threshold_gain_eur']:,.0f})."
    )
    st.caption(
        f"This is an ESTIMATE, not a measured result. It assumes each extra ad euro on mugs and gifts works "
        f"{card['ad_marginal_efficiency']:.0%} as well as today's average, and that "
        f"{card['threshold_keep_share']:.0%} of affected customers still buy. Test it for a month first."
    )

st.caption("All data is fictional. Profit is before rent, salaries and taxes. "
           "Orders not yet invoiced by the carrier and the most recent weeks are left out of the profit figures.")
