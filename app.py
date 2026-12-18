from pathlib import Path

import pandas as pd
import streamlit as st


DATA_FILE = Path(__file__).resolve().parent / "data" / "processed" / "omaha_hpi.csv"

st.set_page_config(page_title="Omaha Housing Trends", layout="wide")
st.title("Omaha Housing Trends")
st.caption("FHFA quarterly House Price Index · Omaha, NE-IA metro · CBSA 36540")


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
    st.line_chart(
        df,
        x="date",
        y="hpi_index_nsa",
        y_label="HPI - Housing Price Index (not dollars)",
    )

with chart_col2:
    st.subheader("Year-over-year HPI change")
    st.line_chart(
        df,
        x="date",
        y="yoy_change_pct",
        y_label="Change vs. same quarter a year earlier (%)",
    )

st.caption(
    "The FHFA HPI is an index measuring changes in home values, not a dollar "
    "home price. Year-over-year change compares the index with the same "
    "quarter one year earlier."
)
