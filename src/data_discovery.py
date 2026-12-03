"""Rebuild CSV provenance statistics and candidate-gauge comparisons."""

from __future__ import annotations

import json
from math import asin, cos, radians, sin, sqrt
from pathlib import Path

import pandas as pd


TIME = "Data Acquisition Time"
CANDIDATES = [
    {"station": "Dibrugarh", "river": "Brahmaputra", "district": "Dibrugarh", "latitude": 27.49, "longitude": 94.85, "warning_m": 104.70, "danger_m": 105.70, "hfl_m": 106.48},
    {"station": "Neamatighat", "river": "Brahmaputra", "district": "Jorhat", "latitude": 26.86, "longitude": 94.25, "warning_m": 84.54, "danger_m": 85.54, "hfl_m": 87.37},
    {"station": "Tezpur", "river": "Brahmaputra", "district": "Sonitpur", "latitude": 26.62, "longitude": 92.80, "warning_m": 64.23, "danger_m": 65.23, "hfl_m": 66.59},
    {"station": "Guwahati D.C. Court", "river": "Brahmaputra", "district": "Kamrup", "latitude": 26.19, "longitude": 91.74, "warning_m": 48.68, "danger_m": 49.68, "hfl_m": 51.46},
    {"station": "Goalpara", "river": "Brahmaputra", "district": "Goalpara", "latitude": 26.20, "longitude": 90.65, "warning_m": 35.27, "danger_m": 36.27, "hfl_m": 37.43},
    {"station": "Dhubri", "river": "Brahmaputra", "district": "Dhubri", "latitude": 26.01, "longitude": 89.99, "warning_m": 27.62, "danger_m": 28.62, "hfl_m": 30.37},
]
RESOURCES = [
    ("assam_river_level_2021_2025.csv", "Assam WRD", "water_level", "m"),
    ("assam_river_level_2026_2030.csv", "Assam WRD", "water_level", "m"),
    ("assam_rainfall_2021_2025.csv", "Assam WRD", "rainfall", "mm"),
    ("assam_rainfall_2026_2030.csv", "Assam WRD", "rainfall", "mm"),
    ("cwc_assam_rainfall_2021_2025.csv", "CWC", "rainfall", "mm"),
    ("cwc_assam_rainfall_2026_2030.csv", "CWC", "rainfall", "mm"),
    ("cwc_arunachal_discharge_1970_2025.csv", "CWC", "discharge", "m3/sec"),
    ("cwc_arunachal_discharge_2026_2030.csv", "CWC", "discharge", "m3/sec"),
    ("cwc_minor_rivers_manual_2021_2025.csv", "CWC", "water_level_manual", "m"),
]
VALUE_COLUMNS = {
    "water_level": "River Water Level Telemetry Hourly (meter)",
    "water_level_manual": "River Water Level Manual Hourly (meter)",
    "rainfall": "Telemetry Hourly Rainfall (mm)",
    "discharge": "Telemetry Hourly River Water Discharge (m3/sec)",
}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    lat1, lon1, lat2, lon2 = map(radians, (lat1, lon1, lat2, lon2))
    dlat, dlon = lat2 - lat1, lon2 - lon1
    a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    return 6371 * 2 * asin(sqrt(a))


def parse_source_time(values: pd.Series) -> pd.Series:
    return pd.to_datetime(values, format="%d-%m-%Y %H:%M", errors="coerce")


def audit_project(project: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    raw = project / "data" / "raw"
    metadata = project / "data" / "metadata"
    metadata.mkdir(parents=True, exist_ok=True)
    resource_rows, actual_station_rows = [], []
    loaded: dict[str, pd.DataFrame] = {}
    for filename, agency, kind, unit in RESOURCES:
        path = raw / filename
        if not path.exists():
            continue
        df = pd.read_csv(path, low_memory=False)
        loaded[filename] = df
        stamps = parse_source_time(df[TIME])
        station_col = df["Station"].astype("string")
        value_col = VALUE_COLUMNS[kind]
        valid_values = pd.to_numeric(df[value_col], errors="coerce")
        resource_rows.append(
            {
                "file": filename,
                "agency": agency,
                "variable": kind,
                "unit": unit,
                "records": len(df),
                "station_count": int(station_col.nunique()),
                "start": str(stamps.min()),
                "end": str(stamps.max()),
                "bad_timestamps": int(stamps.isna().sum()),
                "valid_measurements": int(valid_values.notna().sum()),
                "missing_measurements": int(valid_values.isna().sum()),
                "exact_duplicate_station_timestamps": int(df.assign(_stamp=stamps).duplicated(["Station", "_stamp"]).sum()),
                "columns": ",".join(map(str, df.columns)),
                "station_names": " | ".join(sorted(station_col.dropna().unique().tolist())),
            }
        )

    ffs_file = "cwc_ffs_neamatighat_hhs.csv"
    ffs_path = raw / ffs_file
    ffs_metadata_path = metadata / "cwc_ffs_neamatighat_metadata.json"
    ffs_metadata: dict[str, object] = {}
    if ffs_path.exists():
        ffs = pd.read_csv(ffs_path, low_memory=False)
        ffs["timestamp"] = pd.to_datetime(ffs["timestamp"], errors="coerce")
        ffs_value = pd.to_numeric(ffs["data_validated_value"], errors="coerce").fillna(
            pd.to_numeric(ffs["data_value"], errors="coerce")
        )
        ffs_times = ffs["timestamp"].dropna().drop_duplicates().sort_values()
        resource_rows.append(
            {
                "file": ffs_file,
                "agency": "Central Water Commission via Flood Forecast System",
                "variable": "water_level",
                "unit": "m (validated against CWC bulletin)",
                "records": len(ffs),
                "station_count": int(ffs["station_code"].nunique()),
                "start": str(ffs["timestamp"].min()),
                "end": str(ffs["timestamp"].max()),
                "bad_timestamps": int(ffs["timestamp"].isna().sum()),
                "valid_measurements": int(ffs_value.notna().sum()),
                "missing_measurements": int(ffs_value.isna().sum()),
                "exact_duplicate_station_timestamps": int(
                    ffs.duplicated(["station_code", "timestamp"]).sum()
                ),
                "columns": ",".join(map(str, ffs.columns)),
                "station_names": "Neamatighat (019-UBDDIB)",
            }
        )
        loaded[ffs_file] = ffs.assign(_level_m=ffs_value)
        if ffs_metadata_path.exists():
            ffs_metadata = json.loads(ffs_metadata_path.read_text(encoding="utf-8"))
    level_file = "assam_river_level_2021_2025.csv"
    if level_file in loaded:
        level = loaded[level_file].copy()
        level["timestamp"] = parse_source_time(level[TIME])
        value_col = "River Water Level Telemetry Hourly (meter)"
        for name, group in level.groupby("Station"):
            times = group["timestamp"].dropna().drop_duplicates().sort_values()
            hour_span = max(1, int((times.max().floor("h") - times.min().floor("h")).total_seconds() // 3600) + 1)
            values = pd.to_numeric(group[value_col], errors="coerce")
            q1, q3 = values.quantile([0.25, 0.75])
            upper = q3 + 1.5 * (q3 - q1)
            meta = group.iloc[0]
            actual_station_rows.append(
                {
                    "station_name": name,
                    "station_type": "observed_Assam_WRD_stage",
                    "river": meta.get("River"),
                    "district": meta.get("District"),
                    "latitude": meta.get("Latitude"),
                    "longitude": meta.get("Longitude"),
                    "raw_rows": len(group),
                    "unique_timestamps": len(times),
                    "duplicate_rows": len(group) - len(times),
                    "start": str(times.min()),
                    "end": str(times.max()),
                    "hourly_coverage_pct": round(100 * times.dt.floor("h").nunique() / hour_span, 2),
                    "median_interval_minutes": round(times.diff().dropna().dt.total_seconds().median() / 60, 2),
                    "nearest_assam_rain_station_km": 0.0,
                    "nearest_assam_rain_station": name if name in set(loaded.get("assam_rainfall_2021_2025.csv", pd.DataFrame()).get("Station", [])) else "not exact-name matched",
                    "warning_m": None,
                    "danger_m": None,
                    "hfl_m": None,
                    "review_values_above_1_5_iqr": int((values > upper).sum()),
                    "note": "River field and gauge references require provider confirmation; statistical flags are review-only.",
                }
            )

    manual_level_file = "cwc_minor_rivers_manual_2021_2025.csv"
    if manual_level_file in loaded:
        manual = loaded[manual_level_file].copy()
        manual["timestamp"] = parse_source_time(manual[TIME])
        value_col = "River Water Level Manual Hourly (meter)"
        for name, group in manual.groupby("Station"):
            times = group["timestamp"].dropna().drop_duplicates().sort_values()
            hour_span = max(1, int((times.max().floor("h") - times.min().floor("h")).total_seconds() // 3600) + 1)
            values = pd.to_numeric(group[value_col], errors="coerce")
            q1, q3 = values.quantile([0.25, 0.75])
            upper = q3 + 1.5 * (q3 - q1)
            meta = group.iloc[0]
            actual_station_rows.append(
                {
                    "station_name": name,
                    "station_type": "CWC_manual_level_regional",
                    "river": meta.get("River"),
                    "district": meta.get("District"),
                    "latitude": meta.get("Latitude"),
                    "longitude": meta.get("Longitude"),
                    "raw_rows": len(group),
                    "unique_timestamps": len(times),
                    "duplicate_rows": len(group) - len(times),
                    "start": str(times.min()),
                    "end": str(times.max()),
                    "hourly_coverage_pct": round(100 * times.dt.floor("h").nunique() / hour_span, 2),
                    "median_interval_minutes": round(times.diff().dropna().dt.total_seconds().median() / 60, 2),
                    "nearest_assam_rain_station_km": None,
                    "nearest_assam_rain_station": None,
                    "warning_m": None,
                    "danger_m": None,
                    "hfl_m": None,
                    "review_values_above_1_5_iqr": int((values > upper).sum()),
                    "note": "CWC regional manual-level resource; station is outside Assam and is not a Neamatighat/Brahmaputra target.",
                }
            )

    cwc_rain = loaded.get("cwc_assam_rainfall_2021_2025.csv", pd.DataFrame())
    wr_rain = loaded.get("assam_rainfall_2021_2025.csv", pd.DataFrame())
    candidate_rows = []
    for candidate in CANDIDATES:
        row = dict(candidate)
        row["station_name"] = candidate["station"]
        row.update({"station_type": "CWC_Brahmaputra_candidate", "raw_rows": 0, "unique_timestamps": 0, "duplicate_rows": 0, "start": "", "end": "", "hourly_coverage_pct": None, "median_interval_minutes": None, "review_values_above_1_5_iqr": None})
        row["nearest_cwc_rain_station"] = ""
        row["nearest_cwc_rain_station_km"] = None
        row["cwc_rain_rows"] = 0
        row["cwc_rain_valid_rows"] = 0
        row["cwc_rain_positive_rows"] = 0
        row["cwc_rain_max_mm"] = None
        row["cwc_rain_start"] = ""
        row["cwc_rain_end"] = ""
        row["nearest_assam_rain_station"] = ""
        row["nearest_assam_rain_station_km"] = None
        row["assam_rain_rows"] = 0
        row["assam_rain_valid_rows"] = 0
        row["assam_rain_positive_rows"] = 0
        row["assam_rain_max_mm"] = None
        row["threshold_source"] = "CWC Appraisal of Floods 2024, Annex II"
        row["note"] = "No matching gauge in downloaded NWDP Assam or CWC regional stage CSVs."
        if candidate["station"] == "Neamatighat" and ffs_file in loaded:
            ffs = loaded[ffs_file]
            stamps = ffs["timestamp"].dropna().drop_duplicates().sort_values()
            hourly_bins = stamps.dt.floor("h").nunique()
            hour_span = max(
                1,
                int((stamps.max().floor("h") - stamps.min().floor("h")).total_seconds() // 3600) + 1,
            )
            static = ffs_metadata.get("station", {})
            row.update(
                {
                    "raw_rows": len(ffs),
                    "unique_timestamps": int(ffs["timestamp"].nunique()),
                    "duplicate_rows": int(ffs.duplicated(["station_code", "timestamp"]).sum()),
                    "start": str(ffs["timestamp"].min()),
                    "end": str(ffs["timestamp"].max()),
                    "hourly_coverage_pct": round(100 * hourly_bins / hour_span, 2),
                    "median_interval_minutes": round(
                        stamps.diff().dropna().dt.total_seconds().median() / 60, 2
                    ),
                    "warning_m": static.get("warning_level_m"),
                    "danger_m": static.get("danger_level_m"),
                    "hfl_m": static.get("highest_reported_level_m"),
                    "threshold_source": "CWC FFS active station metadata (019-UBDDIB)",
                    "note": (
                        "CWC FFS stage history matched to station name/coordinates and a CWC daily bulletin. "
                        "2021-2025 hourly coverage is 55.95%; source clock is retained without UTC conversion. "
                        "Assam WRD separately lists danger at 85.04 m; CWC FFS uses 85.54 m."
                    ),
                }
            )
        if not cwc_rain.empty:
            distinct = cwc_rain.drop_duplicates("Station")
            distances = distinct.apply(lambda x: haversine_km(candidate["latitude"], candidate["longitude"], float(x["Latitude"]), float(x["Longitude"])), axis=1)
            match_index = distances.idxmin()
            rain_name = str(distinct.loc[match_index, "Station"])
            matched = cwc_rain.loc[cwc_rain["Station"].astype(str) == rain_name]
            stamps = parse_source_time(matched[TIME])
            values = pd.to_numeric(matched[VALUE_COLUMNS["rainfall"]], errors="coerce")
            row.update({"nearest_cwc_rain_station": rain_name, "nearest_cwc_rain_station_km": round(float(distances.loc[match_index]), 2), "cwc_rain_rows": len(matched), "cwc_rain_valid_rows": int(values.notna().sum()), "cwc_rain_positive_rows": int((values > 0).sum()), "cwc_rain_max_mm": float(values.max()) if values.notna().any() else None, "cwc_rain_start": str(stamps.min()), "cwc_rain_end": str(stamps.max())})
        if not wr_rain.empty:
            distinct = wr_rain.drop_duplicates("Station")
            distances = distinct.apply(lambda x: haversine_km(candidate["latitude"], candidate["longitude"], float(x["Latitude"]), float(x["Longitude"])), axis=1)
            match_index = distances.idxmin()
            rain_name = str(distinct.loc[match_index, "Station"])
            matched = wr_rain.loc[wr_rain["Station"].astype(str) == rain_name]
            values = pd.to_numeric(matched[VALUE_COLUMNS["rainfall"]], errors="coerce")
            row.update({"nearest_assam_rain_station": rain_name, "nearest_assam_rain_station_km": round(float(distances.loc[match_index]), 2), "assam_rain_rows": len(matched), "assam_rain_valid_rows": int(values.notna().sum()), "assam_rain_positive_rows": int((values > 0).sum()), "assam_rain_max_mm": float(values.max()) if values.notna().any() else None})
        candidate_rows.append(row)
    inventory = pd.DataFrame(actual_station_rows + candidate_rows)
    resources = pd.DataFrame(resource_rows)
    missingness = inventory[["station_name", "station_type", "raw_rows", "unique_timestamps", "duplicate_rows", "hourly_coverage_pct", "start", "end", "nearest_cwc_rain_station", "nearest_cwc_rain_station_km", "cwc_rain_rows", "warning_m", "danger_m", "hfl_m", "note"]].copy()
    resources.to_csv(metadata / "resource_audit.csv", index=False)
    inventory.to_csv(metadata / "station_inventory.csv", index=False)
    missingness.to_csv(metadata / "missingness_station_report.csv", index=False)
    return resources, inventory, missingness


if __name__ == "__main__":
    project = Path(__file__).resolve().parents[1]
    resources, stations, _ = audit_project(project)
    print(f"Audited {len(resources)} resources and {len(stations)} gauge/candidate rows.")
    print(resources[["file", "records", "station_count", "start", "end"]].to_string(index=False))
