"""Schema-aware processing for NWDP telemetry and manual CSVs.

Raw observations are never overwritten. Missing hours stay missing; duplicate
sub-hour observations are reduced by median for level and by sum for rainfall,
while source-row counts remain available for audit.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd


TIME_COLUMN = "Data Acquisition Time"
LEVEL_COLUMN = "River Water Level Telemetry Hourly (meter)"
MANUAL_LEVEL_COLUMN = "River Water Level Manual Hourly (meter)"
RAIN_COLUMN = "Telemetry Hourly Rainfall (mm)"
DISCHARGE_COLUMN = "Telemetry Hourly River Water Discharge (m3/sec)"


def read_telemetry(path: Path, value_column: str) -> pd.DataFrame:
    source = pd.read_csv(path, low_memory=False)
    required = {"Station", TIME_COLUMN, value_column}
    missing = required.difference(source.columns)
    if missing:
        raise ValueError(f"{path.name} is missing required columns: {sorted(missing)}")
    frame = source.copy()
    frame["timestamp"] = pd.to_datetime(frame[TIME_COLUMN], format="%d-%m-%Y %H:%M", errors="coerce")
    frame["value"] = pd.to_numeric(frame[value_column], errors="coerce")
    frame["station"] = frame["Station"].astype("string").str.strip()
    frame = frame.dropna(subset=["timestamp", "station"]).sort_values(["station", "timestamp"])
    frame["hour"] = frame["timestamp"].dt.floor("h")
    return frame


def process_resource(path: Path, kind: str) -> pd.DataFrame:
    """Return an hourly table with no interpolation or implicit zero fill."""
    values = {"level": LEVEL_COLUMN, "manual_level": MANUAL_LEVEL_COLUMN, "rainfall": RAIN_COLUMN, "discharge": DISCHARGE_COLUMN}
    if kind not in values:
        raise ValueError(f"kind must be one of {sorted(values)}")
    frame = read_telemetry(path, values[kind])
    metadata = [column for column in ("Latitude", "Longitude", "River", "District") if column in frame.columns]
    exact_agg = {column: (column, "first") for column in metadata}
    exact_agg.update(
        {
            "value": ("value", "median"),
            "source_rows_at_timestamp": ("value", "size"),
            "valid_rows_at_timestamp": ("value", "count"),
        }
    )
    exact = frame.groupby(["station", "timestamp", "hour"], as_index=False).agg(**exact_agg)
    hourly_stat = {"level": "median", "manual_level": "median", "rainfall": "sum", "discharge": "mean"}[kind]
    value_aggregation = (
        (lambda values: values.sum(min_count=1))
        if kind == "rainfall"
        else hourly_stat
    )
    hourly_agg = {
        "value": ("value", value_aggregation),
        "raw_sample_count": ("source_rows_at_timestamp", "sum"),
        "valid_value_count": ("valid_rows_at_timestamp", "sum"),
        "exact_timestamp_count": ("timestamp", "nunique"),
        "duplicate_source_rows": ("source_rows_at_timestamp", lambda values: int((values - 1).sum())),
    }
    for column in metadata:
        hourly_agg[column.lower()] = (column, "first")
    grouped = exact.groupby(["station", "hour"], as_index=False).agg(**hourly_agg)
    grouped = grouped.rename(columns={"hour": "timestamp", "value": f"{kind}_value"})
    grouped["kind"] = kind
    grouped["review_duplicate_hour"] = (grouped["exact_timestamp_count"] > 1) | (grouped["duplicate_source_rows"] > 0)
    grouped["aggregation"] = {"level": "median", "manual_level": "median", "rainfall": "sum after exact-timestamp deduplication", "discharge": "mean"}[kind]
    return grouped.sort_values(["station", "timestamp"]).reset_index(drop=True)


def process_ffs_stage(path: Path) -> pd.DataFrame:
    """Process the sanitized CWC FFS station extract into observed hourly levels.

    The API's validated value is preferred when present; otherwise the CWC
    source value is retained. Exact-time repeats and multiple readings within
    one hour are reduced by median. No missing hours are created or filled.
    """
    source = pd.read_csv(path, low_memory=False)
    required = {"station_code", "timestamp", "datatype_code", "data_value", "data_validated_value"}
    missing = required.difference(source.columns)
    if missing:
        raise ValueError(f"{path.name} is missing required columns: {sorted(missing)}")
    if source.empty:
        return pd.DataFrame(
            columns=["station", "timestamp", "level_m", "raw_sample_count", "exact_timestamp_count", "duplicate_source_rows"]
        )
    if not source["station_code"].astype(str).str.strip().str.upper().eq("019-UBDDIB").all():
        raise ValueError("CWC FFS extract contains an unexpected station code")
    if not source["datatype_code"].astype(str).str.strip().str.upper().eq("HHS").all():
        raise ValueError("CWC FFS extract contains an unexpected datatype code")

    frame = source.copy()
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="coerce")
    validated = pd.to_numeric(frame["data_validated_value"], errors="coerce")
    raw_value = pd.to_numeric(frame["data_value"], errors="coerce")
    frame["value"] = validated.where(validated.notna(), raw_value)
    frame["used_validated_value"] = validated.notna()
    frame = frame.dropna(subset=["timestamp", "value"]).sort_values("timestamp")
    frame["hour"] = frame["timestamp"].dt.floor("h")

    exact = frame.groupby(["timestamp", "hour"], as_index=False).agg(
        value=("value", "median"),
        source_rows_at_timestamp=("value", "size"),
        validated_values_at_timestamp=("used_validated_value", "sum"),
    )
    hourly = exact.groupby("hour", as_index=False).agg(
        level_m=("value", "median"),
        raw_sample_count=("source_rows_at_timestamp", "sum"),
        exact_timestamp_count=("timestamp", "nunique"),
        duplicate_source_rows=("source_rows_at_timestamp", lambda values: int((values - 1).sum())),
        validated_value_count=("validated_values_at_timestamp", "sum"),
    )
    hourly = hourly.rename(columns={"hour": "timestamp"})
    hourly.insert(0, "station", "Neamatighat")
    return hourly.sort_values("timestamp").reset_index(drop=True)


def build_processed(project_dir: Path) -> dict[str, pd.DataFrame]:
    raw = project_dir / "data" / "raw"
    processed = project_dir / "data" / "processed"
    processed.mkdir(parents=True, exist_ok=True)
    specifications = {
        "level_2021_2025": ("assam_river_level_2021_2025.csv", "level"),
        "level_2026_2030": ("assam_river_level_2026_2030.csv", "level"),
        "rain_assam_2021_2025": ("assam_rainfall_2021_2025.csv", "rainfall"),
        "rain_assam_2026_2030": ("assam_rainfall_2026_2030.csv", "rainfall"),
        "rain_cwc_2021_2025": ("cwc_assam_rainfall_2021_2025.csv", "rainfall"),
        "rain_cwc_2026_2030": ("cwc_assam_rainfall_2026_2030.csv", "rainfall"),
        "discharge_arunachal_1970_2025": ("cwc_arunachal_discharge_1970_2025.csv", "discharge"),
        "discharge_arunachal_2026_2030": ("cwc_arunachal_discharge_2026_2030.csv", "discharge"),
        "cwc_minor_rivers_manual_2021_2025": ("cwc_minor_rivers_manual_2021_2025.csv", "manual_level"),
    }
    output: dict[str, pd.DataFrame] = {}
    for name, (filename, kind) in specifications.items():
        path = raw / filename
        if not path.exists():
            continue
        table = process_resource(path, kind)
        table.to_csv(processed / f"{name}_hourly.csv", index=False)
        output[name] = table

    ffs_path = raw / "cwc_ffs_neamatighat_hhs.csv"
    if ffs_path.exists():
        table = process_ffs_stage(ffs_path)
        table.to_csv(processed / "cwc_ffs_neamatighat_stage_hourly.csv", index=False)
        table[["station", "timestamp", "level_m"]].to_csv(processed / "model_input.csv", index=False)
        output["cwc_ffs_neamatighat_stage"] = table
    return output


if __name__ == "__main__":
    project = Path(__file__).resolve().parents[1]
    frames = build_processed(project)
    for name, frame in frames.items():
        print(f"{name}: {len(frame):,} station-hour rows")
