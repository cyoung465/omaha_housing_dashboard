from datetime import UTC, datetime
import json
from pathlib import Path

import pandas as pd
import requests


ROOT = Path(__file__).resolve().parent
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"

SOURCE_URL = "https://www.fhfa.gov/hpi/download/monthly/hpi_master.csv"
RAW_FILE = RAW_DIR / "fhfa_hpi_master.csv"
OUTPUT_FILE = PROCESSED_DIR / "omaha_hpi.csv"
METADATA_FILE = PROCESSED_DIR / "omaha_hpi_metadata.json"

ZILLOW_SOURCE_URL = (
    "https://files.zillowstatic.com/research/public_csvs/zhvi/"
    "Metro_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv"
)
ZILLOW_RAW_FILE = RAW_DIR / "zillow_zhvi_metro.csv"
ZILLOW_OUTPUT_FILE = PROCESSED_DIR / "omaha_zhvi.csv"
ZILLOW_METADATA_FILE = PROCESSED_DIR / "omaha_zhvi_metadata.json"

METRO_SEARCH = "Omaha-Council Bluffs"
FHFA_PLACE_ID = "36540"
ZILLOW_REGION_ID = "394938"


def download_source() -> None:
    """Download FHFA's current master CSV to data/raw."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    temp_file = RAW_FILE.with_suffix(".csv.part")
    headers = {"User-Agent": "OmahaHousingTrendsPortfolio/0.1"}

    with requests.get(
        SOURCE_URL,
        headers=headers,
        stream=True,
        timeout=(15, 180),
    ) as response:
        response.raise_for_status()

        with temp_file.open("wb") as f:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    f.write(chunk)

    if not temp_file.exists() or temp_file.stat().st_size == 0:
        temp_file.unlink(missing_ok=True)
        raise RuntimeError("FHFA download was empty.")

    temp_file.replace(RAW_FILE)


def download_zillow_source() -> None:
    """Download Zillow Research's public metro ZHVI CSV to data/raw."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    temp_file = ZILLOW_RAW_FILE.with_suffix(".csv.part")
    headers = {"User-Agent": "OmahaHousingTrendsPortfolio/0.1"}

    with requests.get(
        ZILLOW_SOURCE_URL,
        headers=headers,
        stream=True,
        timeout=(15, 180),
    ) as response:
        response.raise_for_status()

        with temp_file.open("wb") as f:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    f.write(chunk)

    if not temp_file.exists() or temp_file.stat().st_size == 0:
        temp_file.unlink(missing_ok=True)
        raise RuntimeError("Zillow ZHVI download was empty.")

    temp_file.replace(ZILLOW_RAW_FILE)


def build_omaha_series() -> pd.DataFrame:
    """Filter FHFA data to the traditional quarterly metro HPI series."""
    df = pd.read_csv(RAW_FILE, dtype={"place_id": "string"}, low_memory=False)

    required_columns = {
        "hpi_type",
        "hpi_flavor",
        "frequency",
        "level",
        "place_name",
        "place_id",
        "yr",
        "period",
        "index_nsa",
    }
    missing = required_columns - set(df.columns)
    if missing:
        raise ValueError(f"FHFA file is missing expected columns: {sorted(missing)}")

    place_id_match = (
        df["place_id"].astype("string").str.zfill(5) == FHFA_PLACE_ID
    )

    series = df.loc[
        (df["hpi_type"] == "traditional")
        & (df["hpi_flavor"] == "all-transactions")
        & (df["frequency"] == "quarterly")
        & (df["level"] == "MSA")
        & place_id_match
    ].copy()


    if series.empty:
        candidates = (
            df.loc[
                (df["level"] == "MSA")
                & df["place_name"].astype("string").str.contains(
                    "Omaha", case=False, na=False
                ),
                "place_name",
            ]
            .dropna()
            .drop_duplicates()
            .tolist()
        )
        raise ValueError(
            "No Omaha-Council Bluffs series matched the selected filters. "
            f"Omaha MSA names found in the file: {candidates}"
        )

    metro_names = series["place_name"].dropna().unique()
    place_ids = series["place_id"].dropna().unique()
    if len(metro_names) != 1 or len(place_ids) != 1:
        raise ValueError(
            "Expected one metro series, but found "
            f"names={metro_names.tolist()}, place_ids={place_ids.tolist()}"
        )

    series["yr"] = pd.to_numeric(series["yr"], errors="coerce")
    series["period"] = pd.to_numeric(series["period"], errors="coerce")
    series["index_nsa"] = pd.to_numeric(series["index_nsa"], errors="coerce")

    if series[["yr", "period", "index_nsa"]].isna().any().any():
        raise ValueError("The selected FHFA series contains missing or nonnumeric values.")

    if not series["period"].between(1, 4).all():
        raise ValueError("Expected quarterly periods numbered 1 through 4.")

    year = series["yr"].astype("int64")
    quarter = series["period"].astype("int64")

    if not quarter.isin([1, 2, 3, 4]).all():
        raise ValueError(f"Unexpected quarter values: {sorted(quarter.unique())}")

    month = quarter.map({1: 1, 2: 4, 3: 7, 4: 10}).astype("int64")
    date_text = year.astype(str) + "-" + month.astype(str).str.zfill(2) + "-01"
    series["date"] = pd.to_datetime(date_text, format="%Y-%m-%d", errors="raise")


    series = series.sort_values("date").reset_index(drop=True)

    if series["date"].duplicated().any():
        raise ValueError("Duplicate quarters found in the selected FHFA series.")

    # A four-quarter change compares the index with the same quarter a year earlier.
    series["yoy_change_pct"] = (
        series["index_nsa"].pct_change(periods=4, fill_method=None) * 100
    )

    result = pd.DataFrame(
        {
            "date": series["date"],
            "year": series["yr"].astype(int),
            "quarter": series["period"].astype(int),
            "metro": series["place_name"],
            "place_id": series["place_id"],
            "hpi_index_nsa": series["index_nsa"],
            "yoy_change_pct": series["yoy_change_pct"],
            "hpi_type": series["hpi_type"],
            "hpi_flavor": series["hpi_flavor"],
        }
    )

    return result


def build_omaha_zhvi_series() -> pd.DataFrame:
    """Filter Zillow's monthly ZHVI CSV to the Omaha metro series."""
    df = pd.read_csv(
        ZILLOW_RAW_FILE,
        dtype={"RegionID": "string"},
        low_memory=False,
    )

    required_columns = {"RegionID", "RegionName", "RegionType", "StateName"}
    missing = required_columns - set(df.columns)
    if missing:
        raise ValueError(f"Zillow file is missing expected columns: {sorted(missing)}")

    series = df.loc[
        (df["RegionID"].astype("string") == ZILLOW_REGION_ID)
        & (df["RegionType"] == "msa")
    ].copy()
    if len(series) != 1:
        candidates = (
            df.loc[
                df["RegionName"].astype("string").str.contains(
                    "Omaha", case=False, na=False
                ),
                ["RegionID", "RegionName", "RegionType", "StateName"],
            ]
            .drop_duplicates()
            .to_dict(orient="records")
        )
        raise ValueError(
            "Expected one Omaha MSA row in the Zillow file for RegionID "
            f"{ZILLOW_REGION_ID}; found {len(series)}. Candidates: {candidates}"
        )

    date_columns = []
    for column in df.columns:
        if not isinstance(column, str):
            continue
        try:
            pd.to_datetime(column, format="%Y-%m-%d", errors="raise")
        except ValueError:
            continue
        date_columns.append(column)

    date_columns.sort()
    if not date_columns:
        raise ValueError("No monthly date columns found in the Zillow file.")

    raw_values = series[date_columns].iloc[0].tolist()
    numeric_values = pd.to_numeric(raw_values, errors="coerce")
    result = pd.DataFrame(
        {
            "date": pd.to_datetime(date_columns, format="%Y-%m-%d", errors="raise"),
            "zhvi_value_usd": numeric_values,
        }
    ).dropna(subset=["zhvi_value_usd"])

    if result.empty:
        raise ValueError("The selected Zillow Omaha series contains no values.")
    if result["date"].duplicated().any():
        raise ValueError("Duplicate months found in the selected Zillow series.")
    if not result["date"].dt.is_month_end.all():
        raise ValueError("Expected Zillow monthly dates to fall at month end.")
    if bool((result["zhvi_value_usd"] <= 0).any()):
        raise ValueError("The selected Zillow series contains nonpositive values.")

    result = result.sort_values("date").reset_index(drop=True)
    result["yoy_change_pct"] = (
        result["zhvi_value_usd"].pct_change(periods=12, fill_method=None) * 100
    )
    result.insert(1, "region_id", ZILLOW_REGION_ID)
    result.insert(2, "metro", series.iloc[0]["RegionName"])

    return result


def main() -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    print("Downloading FHFA HPI master file...")
    download_source()

    print("Downloading Zillow Research ZHVI file...")
    download_zillow_source()

    print("Filtering FHFA Omaha-Council Bluffs metro series...")
    data = build_omaha_series()

    print("Filtering Zillow Omaha metro series...")
    zillow_data = build_omaha_zhvi_series()

    temp_output = OUTPUT_FILE.with_suffix(".csv.tmp")
    data.to_csv(temp_output, index=False)
    temp_output.replace(OUTPUT_FILE)

    metadata = {
        "source": "Federal Housing Finance Agency House Price Index",
        "source_url": SOURCE_URL,
        "downloaded_at_utc": datetime.now(UTC).isoformat(),
        "series": {
            "metro_search": METRO_SEARCH,
            "hpi_type": "traditional",
            "hpi_flavor": "all-transactions",
            "frequency": "quarterly",
            "geography_level": "MSA",
            "measure": "index_nsa",
        },
        "row_count": len(data),
        "first_date": data["date"].min().date().isoformat(),
        "last_date": data["date"].max().date().isoformat(),
        "output_file": str(OUTPUT_FILE.relative_to(ROOT)),
    }

    METADATA_FILE.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    temp_zillow_output = ZILLOW_OUTPUT_FILE.with_suffix(".csv.tmp")
    zillow_data.to_csv(temp_zillow_output, index=False)
    temp_zillow_output.replace(ZILLOW_OUTPUT_FILE)

    zillow_metadata = {
        "source": "Zillow Research Zillow Home Value Index (ZHVI)",
        "source_url": ZILLOW_SOURCE_URL,
        "downloaded_at_utc": datetime.now(UTC).isoformat(),
        "series": {
            "zillow_region_id": ZILLOW_REGION_ID,
            "source_metro_name": str(zillow_data["metro"].iloc[0]),
            "region_type": "msa",
            "cbsa_code": "36540",
            "cbsa_name": "Omaha-Council Bluffs, NE-IA",
            "home_type": "single-family residences, condos, and co-ops",
            "tier": "0.33-0.67 (middle tier)",
            "smoothing": "smoothed",
            "seasonal_adjustment": "seasonally adjusted",
            "frequency": "monthly",
            "measure": "typical home value in U.S. dollars",
        },
        "row_count": len(zillow_data),
        "first_date": zillow_data["date"].min().date().isoformat(),
        "last_date": zillow_data["date"].max().date().isoformat(),
        "output_file": str(ZILLOW_OUTPUT_FILE.relative_to(ROOT)),
    }
    ZILLOW_METADATA_FILE.write_text(
        json.dumps(zillow_metadata, indent=2), encoding="utf-8"
    )

    print(f"Saved {len(data)} quarterly FHFA observations to {OUTPUT_FILE}")
    print(f"Latest FHFA quarter: {data['date'].max().date()}")
    print(f"Saved {len(zillow_data)} monthly Zillow observations to {ZILLOW_OUTPUT_FILE}")
    print(f"Latest Zillow month: {zillow_data['date'].max().date()}")


if __name__ == "__main__":
    main()
