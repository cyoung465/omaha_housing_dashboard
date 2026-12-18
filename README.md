# Omaha Housing Trends

A small Streamlit dashboard for exploring home-value trends in the Omaha, Nebraska–Iowa metro area using public data from the Federal Housing Finance Agency (FHFA) and Zillow Research. The project does not ingest Paragon, MLS, or other paid proprietary listing data.

The dashboard presents two distinct public series for the Omaha, NE-IA metro (CBSA 36540): FHFA’s quarterly House Price Index (HPI), and Zillow Research’s monthly Zillow Home Value Index (ZHVI) estimate.

Visit [omahahousingdashboard.streamlit.app](https://omahahousingdashboard.streamlit.app/) to view the dashboard online - otherwise pull this repo and run it(instructions below).

## Dashboard

The app displays:

- The latest quarter with a year-over-year observation
- The FHFA HPI index value for that quarter
- The percentage change from the same quarter one year earlier
- FHFA quarterly index level and year-over-year change charts
- Zillow monthly estimated typical home value in dollars and year-over-year change charts

**These measures are not interchangeable.** The FHFA HPI is an index, not a dollar home price. Zillow’s ZHVI is a modeled estimate of typical home value, not a sale price or median transaction price. They use different methods, units, and frequencies, so the dashboard keeps them in separate sections and charts.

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

### Zillow Research: Zillow Home Value Index (ZHVI)

The pipeline also downloads Zillow Research’s [public metro ZHVI CSV](https://www.zillow.com/research/data/) and selects the Omaha MSA row (`RegionID` `394938`, source label “Omaha, NE”). Zillow’s crosswalk maps this region to CBSA `36540` (“Omaha-Council Bluffs, NE-IA”). The selected series is:

- All homes (single-family residences, condos, and co-ops)
- Middle tier (`0.33–0.67`)
- Smoothed and seasonally adjusted
- Monthly typical home value in U.S. dollars

The monthly series is stored separately in `data/processed/omaha_zhvi.csv`. Its year-over-year change compares each monthly value with the value 12 months earlier, so the first 12 observations have no year-over-year value. Zillow requires clear attribution; the dashboard links to Zillow Research. ZHVI is an estimate for a typical home, not a transaction sale price.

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

Run the ingestion script to download the latest FHFA and Zillow Research files, rebuild both Omaha series, and update their processed CSVs and metadata:

```bash
uv run python ingest.py
```

The pipeline writes:

- `data/raw/fhfa_hpi_master.csv` — downloaded FHFA source file; `data/raw/` is excluded from Git
- `data/raw/zillow_zhvi_metro.csv` — downloaded Zillow Research source file; `data/raw/` is excluded from Git
- `data/processed/omaha_hpi.csv` and `omaha_hpi_metadata.json` — quarterly FHFA series and metadata
- `data/processed/omaha_zhvi.csv` and `omaha_zhvi_metadata.json` — monthly Zillow series and metadata

After refreshing, rerun or refresh the Streamlit app to load the updated processed data. The `Refresh FHFA and Zillow data` GitHub Actions workflow runs on the 1st and 15th of each month at 14:00 UTC(8:00 AM CST) and can also be started manually. It commits the processed files only when either series changes.

## Processed data fields

| Field | Description |
| --- | --- |
| `date` | Quarter start date in the FHFA file; month-end date in the Zillow file |
| `year`, `quarter` | FHFA calendar year and quarter number |
| `metro`, `place_id` | FHFA geography name and place ID |
| `hpi_index_nsa` | FHFA non-seasonally adjusted HPI index value; not a dollar price |
| `region_id` | Zillow Research RegionID (`394938`) |
| `zhvi_value_usd` | Zillow estimated typical home value in U.S. dollars |
| `yoy_change_pct` | Year-over-year change: four quarters for FHFA, 12 months for Zillow |
| `hpi_type`, `hpi_flavor` | FHFA series type and flavor |

## Project layout

```text
app.py                                      Streamlit dashboard
ingest.py                                   FHFA and Zillow download/processing pipeline
data/raw/                                   Downloaded source data (Git-ignored)
data/processed/omaha_hpi.csv               Quarterly FHFA series
data/processed/omaha_hpi_metadata.json     FHFA source and processing metadata
data/processed/omaha_zhvi.csv              Monthly Zillow ZHVI series
data/processed/omaha_zhvi_metadata.json    Zillow source and processing metadata
```
