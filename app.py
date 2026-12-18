from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

DATA_FILE = Path(__file__).resolve().parent / "data" / "processed" / "omaha_hpi.csv"

st.set_page_config(page_title="Omaha Housing Trends", layout="wide")
st.title("Omaha Housing Trends")
st.markdown(
    "**Note:** FHFA quarterly House Price Index · Omaha, NE-IA metro · CBSA 36540"
)


@st.cache_data
def load_data() -> pd.DataFrame:
    df = pd.read_csv(DATA_FILE, parse_dates=["date"])
    return df.sort_values("date")


df = load_data()

latest = df.dropna(subset=["yoy_change_pct"]).iloc[-1]
latest_quarter = f"{int(latest['year'])} Q{int(latest['quarter'])}"

col1, col2, col3 = st.columns(3)
col1.metric("Latest quarter", latest_quarter)
col2.metric("FHFA HPI (Housing Price Index)", f"{latest['hpi_index_nsa']:.2f}")
col3.metric("Index change vs. year ago", f"{latest['yoy_change_pct']:+.2f}%")

chart_col1, chart_col2 = st.columns(2)

with chart_col1:
    st.subheader("Quarterly HPI (Housing Price Index)")

    chart = (
        alt.Chart(df)
        .mark_line()
        .encode(
            x=alt.X("date:T", title="Quarter"),
            y=alt.Y(
                "hpi_index_nsa:Q",
                title="HPI (not dollars)",
            ),
            tooltip=[
                alt.Tooltip("date:T", title="Quarter"),
                alt.Tooltip(
                    "hpi_index_nsa:Q",
                    title="HPI",
                    format=".2f",
                ),
            ],
        )
        .add_params(alt.selection_interval(bind="scales"))
    )
    st.altair_chart(chart, use_container_width=True)


with chart_col2:
    st.subheader("Year-over-year HPI change")

    chart = (
        alt.Chart(df)
        .mark_line()
        .encode(
            x=alt.X("date:T", title="Quarter"),
            y=alt.Y(
                "yoy_change_pct:Q",
                title="Change vs. year ago (%)",
            ),
            tooltip=[
                alt.Tooltip("date:T", title="Quarter"),
                alt.Tooltip(
                    "yoy_change_pct:Q",
                    title="Change vs. year ago",
                    format=".2f",
                    formatType="number",
                ),
            ],
        )
        .add_params(alt.selection_interval(bind="scales"))
    )
    st.altair_chart(chart, use_container_width=True)


st.markdown(
    "The FHFA HPI is an index measuring changes in home values, not a dollar "
    "home price. Year-over-year change compares the index with the same "
    "quarter one year earlier."
)

st.markdown(
    "Data source: [Federal Housing Finance Agency (FHFA) House Price Index]"
    "(https://www.fhfa.gov/hpi/download/monthly/hpi_master.csv)"
)
