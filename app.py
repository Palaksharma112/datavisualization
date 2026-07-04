"""
Sales & Performance Dashboard
-----------------------------
A data visualization dashboard built entirely in Python:
  - Streamlit for the UI (filters, KPI cards, tabs, tables)
  - Pandas for data wrangling
  - Matplotlib + Seaborn for the charts

Run with:  streamlit run app.py
"""

import io
from datetime import datetime

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import streamlit as st

# ---------------------------------------------------------------
# Page setup & visual theme
# ---------------------------------------------------------------
st.set_page_config(
    page_title="Sales & Performance Dashboard",
    page_icon="📊",
    layout="wide",
)

PALETTE = {
    "ink": "#16302b",
    "ink_soft": "#4a5c56",
    "gold": "#b3862f",
    "gold_deep": "#8f6a1f",
    "rust": "#a8452f",
    "paper": "#f4f1e9",
    "white": "#fffdf8",
}
CATEGORY_COLORS = ["#8f6a1f", "#4a5c56", "#a8452f", "#5b7d6b", "#c9a24b"]

sns.set_theme(style="whitegrid", rc={
    "axes.facecolor": PALETTE["white"],
    "figure.facecolor": PALETTE["white"],
    "axes.edgecolor": "#d8d1bd",
    "grid.color": "#e7e1d1",
    "text.color": PALETTE["ink"],
    "axes.labelcolor": PALETTE["ink_soft"],
    "xtick.color": PALETTE["ink_soft"],
    "ytick.color": PALETTE["ink_soft"],
})
plt.rcParams["font.family"] = "sans-serif"

st.markdown(
    """
    <style>
    .block-container{ padding-top: 2rem; }
    div[data-testid="stMetric"]{
        background: #fffdf8;
        border: 1px solid #d8d1bd;
        border-radius: 6px;
        padding: 14px 16px;
    }
    div[data-testid="stMetricLabel"]{ color: #4a5c56; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------
REQUIRED_COLUMNS = ["order_date", "region", "category", "channel", "quantity", "sales", "profit"]


@st.cache_data
def load_sample_data() -> pd.DataFrame:
    df = pd.read_csv("sample_data.csv", parse_dates=["order_date"])
    return df


@st.cache_data
def load_uploaded_data(file_bytes: bytes) -> pd.DataFrame:
    df = pd.read_csv(io.BytesIO(file_bytes))
    # Try to find a date-like column if "order_date" isn't present
    if "order_date" not in df.columns:
        date_col = next((c for c in df.columns if "date" in c.lower()), None)
        if date_col:
            df = df.rename(columns={date_col: "order_date"})
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
    return df


with st.sidebar:
    st.title("📊 Dashboard controls")
    st.caption("Upload your own CSV, or explore with sample data.")

    uploaded = st.file_uploader("Upload a CSV file", type=["csv"])

    if uploaded is not None:
        try:
            df = load_uploaded_data(uploaded.getvalue())
            st.success(f"Loaded {len(df):,} rows from **{uploaded.name}**.")
        except Exception as exc:
            st.error(f"Couldn't read that file: {exc}")
            st.stop()
    else:
        df = load_sample_data()
        st.info("Using built-in sample sales data (2 years, 6,000 orders).")

    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        st.warning(
            "Your file is missing expected column(s): "
            + ", ".join(missing)
            + ". Charts below use whatever columns are available; "
            "for the full dashboard, include: "
            + ", ".join(REQUIRED_COLUMNS)
        )

    st.divider()
    st.subheader("Filters")

    if "order_date" in df.columns and df["order_date"].notna().any():
        min_date = df["order_date"].min().date()
        max_date = df["order_date"].max().date()
        date_range = st.date_input(
            "Date range", value=(min_date, max_date), min_value=min_date, max_value=max_date
        )
    else:
        date_range = None

    def multiselect_filter(col_name, label):
        if col_name in df.columns:
            options = sorted(df[col_name].dropna().unique().tolist())
            return st.multiselect(label, options, default=options)
        return None

    region_sel = multiselect_filter("region", "Region")
    category_sel = multiselect_filter("category", "Category")
    channel_sel = multiselect_filter("channel", "Channel")

# ---------------------------------------------------------------
# Apply filters
# ---------------------------------------------------------------
filtered = df.copy()

if date_range and isinstance(date_range, tuple) and len(date_range) == 2:
    start, end = date_range
    filtered = filtered[
        (filtered["order_date"] >= pd.Timestamp(start))
        & (filtered["order_date"] <= pd.Timestamp(end))
    ]
if region_sel is not None:
    filtered = filtered[filtered["region"].isin(region_sel)]
if category_sel is not None:
    filtered = filtered[filtered["category"].isin(category_sel)]
if channel_sel is not None:
    filtered = filtered[filtered["channel"].isin(channel_sel)]

st.title("Sales & Performance Dashboard")
st.caption(
    f"{len(filtered):,} orders shown · "
    f"{filtered['order_date'].min().date() if len(filtered) else '—'} "
    f"to {filtered['order_date'].max().date() if len(filtered) else '—'}"
)

if filtered.empty:
    st.warning("No rows match the current filters. Try widening the date range or selections.")
    st.stop()

# ---------------------------------------------------------------
# KPI row
# ---------------------------------------------------------------
has_sales = "sales" in filtered.columns
has_profit = "profit" in filtered.columns

total_sales = filtered["sales"].sum() if has_sales else None
total_profit = filtered["profit"].sum() if has_profit else None
total_orders = len(filtered)
avg_order_value = (total_sales / total_orders) if (has_sales and total_orders) else None
margin_pct = (total_profit / total_sales * 100) if (has_sales and has_profit and total_sales) else None

# Compare to the previous period of equal length, for a trend arrow
delta_sales = delta_profit = None
if date_range and isinstance(date_range, tuple) and len(date_range) == 2 and has_sales:
    start, end = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])
    period_len = end - start
    prev_start, prev_end = start - period_len - pd.Timedelta(days=1), start - pd.Timedelta(days=1)
    prev = df[(df["order_date"] >= prev_start) & (df["order_date"] <= prev_end)]
    if region_sel is not None:
        prev = prev[prev["region"].isin(region_sel)]
    if category_sel is not None:
        prev = prev[prev["category"].isin(category_sel)]
    if channel_sel is not None:
        prev = prev[prev["channel"].isin(channel_sel)]
    if len(prev):
        prev_sales = prev["sales"].sum()
        delta_sales = ((total_sales - prev_sales) / prev_sales * 100) if prev_sales else None
        if has_profit:
            prev_profit = prev["profit"].sum()
            delta_profit = ((total_profit - prev_profit) / prev_profit * 100) if prev_profit else None

col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("Total sales", f"${total_sales:,.0f}" if has_sales else "—",
            f"{delta_sales:+.1f}% vs prior period" if delta_sales is not None else None)
col2.metric("Total profit", f"${total_profit:,.0f}" if has_profit else "—",
            f"{delta_profit:+.1f}% vs prior period" if delta_profit is not None else None)
col3.metric("Orders", f"{total_orders:,}")
col4.metric("Avg order value", f"${avg_order_value:,.2f}" if avg_order_value is not None else "—")
col5.metric("Profit margin", f"{margin_pct:,.1f}%" if margin_pct is not None else "—")

st.markdown("")

# ---------------------------------------------------------------
# Storytelling — auto-generated narrative
# ---------------------------------------------------------------
def build_story(data: pd.DataFrame) -> str:
    if not has_sales:
        return "Add a `sales` column to unlock automatic insights."

    lines = []
    if "category" in data.columns:
        by_cat = data.groupby("category")["sales"].sum().sort_values(ascending=False)
        if len(by_cat):
            top_cat = by_cat.index[0]
            top_cat_share = by_cat.iloc[0] / by_cat.sum() * 100
            lines.append(f"**{top_cat}** leads the mix at **{top_cat_share:.0f}%** of total sales.")

    if "region" in data.columns:
        by_region = data.groupby("region")["sales"].sum().sort_values(ascending=False)
        if len(by_region):
            lines.append(f"**{by_region.index[0]}** is the strongest region, generating ${by_region.iloc[0]:,.0f}.")

    if "order_date" in data.columns and data["order_date"].notna().any():
        monthly = data.set_index("order_date").resample("ME")["sales"].sum()
        monthly = monthly[monthly > 0]
        if len(monthly) >= 2:
            trend = "climbing" if monthly.iloc[-1] > monthly.iloc[0] else "cooling off"
            lines.append(f"Monthly sales are **{trend}** across the selected window.")

    if has_profit and "channel" in data.columns:
        by_channel = data.groupby("channel").apply(
            lambda g: g["profit"].sum() / g["sales"].sum() * 100 if g["sales"].sum() else 0
        ).sort_values(ascending=False)
        if len(by_channel):
            lines.append(f"**{by_channel.index[0]}** is the most profitable channel at **{by_channel.iloc[0]:.0f}%** margin.")

    return " ".join(lines) if lines else "Not enough data in the current filters to summarize."


st.info(build_story(filtered), icon="💡")

# ---------------------------------------------------------------
# Tabs: Trends / Breakdown / Distribution / Data
# ---------------------------------------------------------------
tab_trends, tab_breakdown, tab_distribution, tab_data = st.tabs(
    ["📈 Trends", "🧩 Breakdown", "📊 Distribution", "🗂 Data"]
)

with tab_trends:
    if has_sales and "order_date" in filtered.columns:
        monthly = filtered.set_index("order_date").resample("ME")[
            [c for c in ["sales", "profit"] if c in filtered.columns]
        ].sum().reset_index()

        fig, ax = plt.subplots(figsize=(10, 4.2))
        ax.plot(monthly["order_date"], monthly["sales"], marker="o", color=PALETTE["gold_deep"], label="Sales")
        if has_profit:
            ax.plot(monthly["order_date"], monthly["profit"], marker="o", color=PALETTE["rust"], label="Profit")
        ax.set_title("Monthly sales & profit", fontsize=13, color=PALETTE["ink"], loc="left", pad=12)
        ax.set_ylabel("$")
        ax.legend(frameon=False)
        fig.autofmt_xdate()
        sns.despine(fig)
        st.pyplot(fig, width='stretch')
    else:
        st.write("Need `order_date` and `sales` columns to plot a trend.")

    if has_sales and "channel" in filtered.columns and "order_date" in filtered.columns:
        by_channel_month = (
            filtered.set_index("order_date")
            .groupby("channel")
            .resample("ME")["sales"].sum()
            .reset_index()
        )
        n_channels = by_channel_month["channel"].nunique()
        fig2, ax2 = plt.subplots(figsize=(10, 3.6))
        sns.lineplot(
            data=by_channel_month, x="order_date", y="sales", hue="channel",
            palette=CATEGORY_COLORS[:n_channels], marker="o", ax=ax2,
        )
        ax2.set_title("Sales by channel over time", fontsize=13, color=PALETTE["ink"], loc="left", pad=12)
        ax2.set_ylabel("$")
        ax2.legend(title="", frameon=False, loc="upper left")
        fig2.autofmt_xdate()
        sns.despine(fig2)
        st.pyplot(fig2, width='stretch')

with tab_breakdown:
    c1, c2 = st.columns(2)

    with c1:
        if has_sales and "category" in filtered.columns:
            by_cat = filtered.groupby("category")["sales"].sum().sort_values(ascending=True)
            fig3, ax3 = plt.subplots(figsize=(5.2, 4))
            ax3.barh(by_cat.index, by_cat.values, color=CATEGORY_COLORS[: len(by_cat)])
            ax3.set_title("Sales by category", fontsize=13, color=PALETTE["ink"], loc="left", pad=12)
            ax3.set_xlabel("$")
            sns.despine(fig3)
            st.pyplot(fig3, width='stretch')

    with c2:
        if has_sales and "region" in filtered.columns:
            by_region = filtered.groupby("region")["sales"].sum().sort_values(ascending=True)
            fig4, ax4 = plt.subplots(figsize=(5.2, 4))
            ax4.barh(by_region.index, by_region.values, color=CATEGORY_COLORS[: len(by_region)])
            ax4.set_title("Sales by region", fontsize=13, color=PALETTE["ink"], loc="left", pad=12)
            ax4.set_xlabel("$")
            sns.despine(fig4)
            st.pyplot(fig4, width='stretch')

    if has_sales and "channel" in filtered.columns:
        by_channel = filtered.groupby("channel")["sales"].sum().sort_values(ascending=False)
        fig5, ax5 = plt.subplots(figsize=(10, 3.2))
        ax5.bar(by_channel.index, by_channel.values, color=PALETTE["gold_deep"], width=0.5)
        ax5.set_title("Sales by channel", fontsize=13, color=PALETTE["ink"], loc="left", pad=12)
        ax5.set_ylabel("$")
        sns.despine(fig5)
        st.pyplot(fig5, width='stretch')

with tab_distribution:
    c3, c4 = st.columns(2)

    with c3:
        if has_sales and "category" in filtered.columns:
            fig6, ax6 = plt.subplots(figsize=(5.2, 4.2))
            sns.boxplot(
                data=filtered, x="category", y="sales", ax=ax6,
                palette=CATEGORY_COLORS, hue="category", legend=False,
            )
            ax6.set_title("Order value spread by category", fontsize=13, color=PALETTE["ink"], loc="left", pad=12)
            ax6.set_ylabel("Order value ($)")
            ax6.set_xlabel("")
            ax6.tick_params(axis="x", rotation=25)
            sns.despine(fig6)
            st.pyplot(fig6, width='stretch')

    with c4:
        if "quantity" in filtered.columns:
            fig7, ax7 = plt.subplots(figsize=(5.2, 4.2))
            sns.histplot(filtered["quantity"], bins=range(1, filtered["quantity"].max() + 2),
                         color=PALETTE["gold_deep"], ax=ax7)
            ax7.set_title("Units per order", fontsize=13, color=PALETTE["ink"], loc="left", pad=12)
            ax7.set_xlabel("Quantity")
            sns.despine(fig7)
            st.pyplot(fig7, width='stretch')

with tab_data:
    st.dataframe(filtered, width='stretch', height=420)
    csv_bytes = filtered.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download filtered data as CSV",
        data=csv_bytes,
        file_name=f"filtered_data_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
        mime="text/csv",
    )