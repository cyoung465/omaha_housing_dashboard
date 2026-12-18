# Omaha Housing Trends

A small Streamlit dashboard for exploring long-term home-price trends in the Omaha, Nebraska–Iowa metro area using public data from the Federal Housing Finance Agency (FHFA). The project does not use Paragon, MLS, or other proprietary listing data.

Currently, the dashboard shows FHFA’s quarterly House Price Index (HPI) series for the Omaha, NE-IA metro (CBSA 36540), including the index level and its year-over-year percentage change.

Visit [omahahousingdashboard.streamlit.app](https://omahahousingdashboard.streamlit.app/) to view the dashboard online - otherwise pull this repo and run it(instructions below).

## Dashboard

The app displays:

- The latest quarter with a year-over-year observation
- The FHFA HPI index value for that quarter
- The percentage change from the same quarter one year earlier
- A quarterly chart of the HPI index and a separate chart of year-over-year change

**The HPI is an index, not a dollar home price or a median sale price.** The index chart shows changes in home values over time; it should not be read as the price of a typical home. The year-over-year figure compares the index with its value four quarters earlier.

## Data source and selection

The pipeline downloads FHFA’s [House Price Index master CSV](https://www.fhfa.gov/hpi/download/monthly/hpi_master.csv) and selects the following series:

- Geography: metropolitan statistical area (MSA), place ID / CBSA `36540`
- FHFA series type: `traditional`
- HPI flavor: `all-transactions`
- Frequency: quarterly
- Measure: `index_nsa` (non-seasonally adjusted HPI index)

FHFA may label this geography “Omaha, NE-IA”; CBSA 36540 has also been referred to as “Omaha-Council Bluffs, NE-IA.” The pipeline filters by place ID rather than relying on the name, which can vary between data releases.

The year-over-year percentage is calculated as:

```text
(index this quarter / index four quarters earlier - 1) * 100
```

Quarter dates are represented by the first day of the quarter’s first month. The first four observations therefore have no year-over-year value.

## Run locally

The project uses Python 3.13 or newer and [uv](https://docs.astral.sh/uv/).

Install the locked project dependencies:

```bash
uv sync
```

Start the dashboard:

```bash
uv run streamlit run app.py
```

Streamlit will print a local URL to open in your browser.

## Refresh the data

Run the ingestion script to download the latest FHFA master file, rebuild the Omaha series, and update the processed CSV and metadata:

```bash
uv run python ingest.py
```

The pipeline writes:

- `data/raw/fhfa_hpi_master.csv` — downloaded FHFA source file; `data/raw/` is excluded from Git
- `data/processed/omaha_hpi.csv` — cleaned quarterly series used by the dashboard
- `data/processed/omaha_hpi_metadata.json` — source, series selection, download timestamp, and coverage details

After refreshing, rerun or refresh the Streamlit app to load the updated processed data.

## Processed data fields

| Field | Description |
| --- | --- |
| `date` | Quarter start date |
| `year`, `quarter` | Calendar year and quarter number |
| `metro`, `place_id` | FHFA geography name and place ID |
| `hpi_index_nsa` | Non-seasonally adjusted HPI index value; not a dollar price |
| `yoy_change_pct` | Percentage change from the same quarter one year earlier |
| `hpi_type`, `hpi_flavor` | FHFA series type and flavor |

## Project layout

```text
app.py                                      Streamlit dashboard
ingest.py                                   FHFA download and processing pipeline
data/raw/                                   Downloaded source data (Git-ignored)
data/processed/omaha_hpi.csv               Processed series used by the dashboard
data/processed/omaha_hpi_metadata.json     Processing and source metadata
```
