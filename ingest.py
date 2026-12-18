from datetime import datetime, timezone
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

METRO_SEARCH = "Omaha-Council Bluffs"
FHFA_PLACE_ID = "36540"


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


def main() -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    print("Downloading FHFA HPI master file...")
    download_source()

    print("Filtering Omaha-Council Bluffs metro series...")
    data = build_omaha_series()

    temp_output = OUTPUT_FILE.with_suffix(".csv.tmp")
    data.to_csv(temp_output, index=False)
    temp_output.replace(OUTPUT_FILE)

    metadata = {
        "source": "Federal Housing Finance Agency House Price Index",
        "source_url": SOURCE_URL,
        "downloaded_at_utc": datetime.now(timezone.utc).isoformat(),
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

    print(f"Saved {len(data)} quarterly observations to {OUTPUT_FILE}")
    print(f"Latest quarter: {data['date'].max().date()}")


if __name__ == "__main__":
    main()
