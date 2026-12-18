from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

DATA_FILE = Path(__file__).resolve().parent / "data" / "processed" / "omaha_hpi.csv"
ZHVI_DATA_FILE = Path(__file__).resolve().parent / "data" / "processed" / "omaha_zhvi.csv"

st.set_page_config(page_title="Omaha Housing Trends", layout="wide")
st.markdown("# Omaha Housing Trends")
st.markdown("## FHFA quarterly House Price Index · Omaha, NE-IA metro · CBSA 36540")


@st.cache_data
def load_data() -> pd.DataFrame:
    df = pd.read_csv(DATA_FILE, parse_dates=["date"])
    return df.sort_values("date")


@st.cache_data
def load_zhvi_data() -> pd.DataFrame:
    df = pd.read_csv(ZHVI_DATA_FILE, parse_dates=["date"])
    return df.sort_values("date")


def nearest_tooltip_line(
    data: pd.DataFrame,
    x_title: str,
    y_encoding: alt.Y,
    value_field: str,
    tooltip_title: str,
    value_format: str,
):
    nearest = alt.selection_point(
        nearest=True,
        on="pointerover",
        fields=["date"],
        empty=False,
    )

    line = alt.Chart(data).mark_line().encode(
        x=alt.X("date:T", title=x_title),
        y=y_encoding,
    )
    selectors = (
        alt.Chart(data)
        .mark_point()
        .encode(x=alt.X("date:T"), opacity=alt.value(0))
        .add_params(nearest)
    )
    points = line.transform_filter(nearest).mark_point(size=65)
    rules = (
        alt.Chart(data)
        .mark_rule(color="gray")
        .encode(
            x=alt.X("date:T"),
            opacity=alt.condition(nearest, alt.value(0.3), alt.value(0)),
            tooltip=[
                alt.Tooltip("date:T", title=x_title),
                alt.Tooltip(
                    f"{value_field}:Q",
                    title=tooltip_title,
                    format=value_format,
                ),
            ],
        )
        .transform_filter(nearest)
    )

    return alt.layer(line, selectors, points, rules).add_params(
        alt.selection_interval(bind="scales")
    )


df = load_data()
zhvi_df = load_zhvi_data()

latest = df.dropna(subset=["yoy_change_pct"]).iloc[-1]
latest_quarter = f"{int(latest['year'])} Q{int(latest['quarter'])}"

col1, col2, col3 = st.columns(3)
col1.metric("Latest quarter", latest_quarter)
col2.metric("FHFA HPI (Housing Price Index)", f"{latest['hpi_index_nsa']:.2f}")
col3.metric("Index change vs. year ago", f"{latest['yoy_change_pct']:+.2f}%")

chart_col1, chart_col2 = st.columns(2)

with chart_col1:
    st.subheader("Quarterly HPI (Housing Price Index)")

    chart = nearest_tooltip_line(
        df,
        x_title="Quarter",
        y_encoding=alt.Y("hpi_index_nsa:Q", title="HPI (not dollars)"),
        value_field="hpi_index_nsa",
        tooltip_title="HPI",
        value_format=".2f",
    )
    st.altair_chart(chart, width="stretch")


with chart_col2:
    st.subheader("Year-over-year HPI change")

    chart = nearest_tooltip_line(
        df,
        x_title="Quarter",
        y_encoding=alt.Y("yoy_change_pct:Q", title="Change vs. year ago (%)"),
        value_field="yoy_change_pct",
        tooltip_title="Change vs. year ago",
        value_format=".2f",
    )
    st.altair_chart(chart, width="stretch")


st.markdown(
    "The FHFA HPI is an index measuring changes in home values, not a dollar "
    "home price. Year-over-year change compares the index with the same "
    "quarter one year earlier."
)

st.markdown(
    "Data source: [Federal Housing Finance Agency (FHFA) House Price Index]"
    "(https://www.fhfa.gov/hpi/download/monthly/hpi_master.csv)"
)

st.divider()
st.markdown("## Zillow Home Value Index (ZHVI)")
st.markdown(
    "##### Monthly typical home value estimate · Omaha, NE metro (Zillow Region ID "
    "394938; CBSA 36540) · All homes, middle tier, smoothed and seasonally adjusted"
)

latest_zhvi = zhvi_df.dropna(subset=["yoy_change_pct"]).iloc[-1]
latest_zhvi_month = latest_zhvi["date"].strftime("%b %Y")

zhvi_col1, zhvi_col2, zhvi_col3 = st.columns(3)
zhvi_col1.metric("Latest Zillow month", latest_zhvi_month)
zhvi_col2.metric("Typical home value (estimate)", f"${latest_zhvi['zhvi_value_usd']:,.0f}")
zhvi_col3.metric("ZHVI change vs. year ago", f"{latest_zhvi['yoy_change_pct']:+.2f}%")

zhvi_chart_col1, zhvi_chart_col2 = st.columns(2)

with zhvi_chart_col1:
    st.markdown("**Estimated typical home value**")
    zhvi_chart = nearest_tooltip_line(
        zhvi_df,
        x_title="Month",
        y_encoding=alt.Y(
            "zhvi_value_usd:Q",
            title="Typical home value (USD)",
            axis=alt.Axis(format="$,.0f"),
        ),
        value_field="zhvi_value_usd",
        tooltip_title="Typical home value",
        value_format="$,.0f",
    )
    st.altair_chart(zhvi_chart, width="stretch")

with zhvi_chart_col2:
    st.markdown("**Year-over-year change**")
    zhvi_yoy_chart = nearest_tooltip_line(
        zhvi_df,
        x_title="Month",
        y_encoding=alt.Y("yoy_change_pct:Q", title="Change vs. year ago (%)"),
        value_field="yoy_change_pct",
        tooltip_title="Change vs. year ago",
        value_format=".2f",
    )
    st.altair_chart(zhvi_yoy_chart, width="stretch")

st.markdown(
    "ZHVI estimates the value of a typical home; it is not a sale price. "
    "The FHFA index and Zillow dollar estimates use different methods and "
    "should not be compared as if they were the same measure."
)

st.markdown("Data source: [Zillow Research ZHVI](https://www.zillow.com/research/data/)")
