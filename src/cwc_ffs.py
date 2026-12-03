"""Retrieve Neamatighat observations from CWC's public Flood Forecast System.

The API response includes transport/account fields that are not hydrological
measurements. The local CSV preserves the provider's observation timestamp,
station/datatype identifiers, and raw/validated values while excluding those
unneeded fields from the project dataset.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen


BASE_URL = "https://ffs.india-water.gov.in"
STATION_CODE = "019-UBDDIB"
STAGE_CODE = "HHS"
API_PATH = "/iam/api/new-entry-data/specification/"
STATION_API_PATH = "/iam/api/flood-forecast-static/"
GEO_API_PATH = "/iam/api/layer-station-geo/specification/"
OUTPUT_NAME = "cwc_ffs_neamatighat_hhs.csv"
RESOURCE_ID = "cwc_ffs_neamatighat_hhs"
CSV_FIELDS = [
    "station_code",
    "timestamp",
    "datatype_code",
    "data_value",
    "data_validated_value",
]


def _expr(field: str, operator: str, value: str) -> dict[str, object]:
    return {
        "expression": {
            "valueIsRelationField": False,
            "fieldName": field,
            "operator": operator,
            "value": value,
        }
    }


def _get_json(path: str, spec: dict[str, object] | None = None) -> object:
    url = BASE_URL + path
    if spec is not None:
        query = urlencode({"specification": json.dumps(spec, separators=(",", ":"))})
        url = f"{url}?{query}"
    request = Request(
        url,
        headers={
            "User-Agent": "RiverGuardAI/0.1 (student hydrology research)",
            "Accept": "application/json, text/plain, */*",
            "Referer": BASE_URL + "/",
            "Origin": BASE_URL,
        },
    )
    with urlopen(request, timeout=180) as response:
        return json.loads(response.read().decode("utf-8"))


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _find_station_metadata() -> tuple[dict[str, object], dict[str, object]]:
    static_rows = _get_json(STATION_API_PATH)
    static = next(
        (
            row
            for row in static_rows
            if str(row.get("stationCode", "")).strip().upper() == STATION_CODE
        ),
        None,
    )
    if static is None:
        raise RuntimeError(f"CWC FFS did not return station code {STATION_CODE}")

    geo_spec = {
        "where": _expr(
            "layerStationStationCode.floodForecastStaticStationCode.type", "eq", "Level"
        )
    }
    geo_rows = _get_json(GEO_API_PATH, geo_spec)
    geo = next(
        (
            row
            for row in geo_rows
            if str(row.get("stationCode", "")).strip().upper() == STATION_CODE
        ),
        None,
    )
    if geo is None:
        raise RuntimeError(f"CWC FFS did not return location for {STATION_CODE}")
    return static, geo


def _read_observations() -> list[dict[str, object]]:
    spec = {
        "where": _expr("id.stationCode", "eq", STATION_CODE),
        "and": _expr("id.datatypeCode", "eq", STAGE_CODE),
    }
    source_rows = _get_json(API_PATH, spec)
    observations: list[dict[str, object]] = []
    for row in source_rows:
        record_id = row.get("id", {})
        if (
            str(record_id.get("stationCode", "")).strip().upper() != STATION_CODE
            or str(record_id.get("datatypeCode", "")).strip().upper() != STAGE_CODE
        ):
            continue
        observations.append(
            {
                "station_code": record_id.get("stationCode"),
                "timestamp": record_id.get("dataTime"),
                "datatype_code": record_id.get("datatypeCode"),
                "data_value": row.get("dataValue"),
                "data_validated_value": row.get("dataValidatedValue"),
            }
        )
    observations.sort(key=lambda row: str(row.get("timestamp", "")))
    if not observations:
        raise RuntimeError(f"CWC FFS returned no {STAGE_CODE} observations for {STATION_CODE}")
    return observations


def collect_ffs_stage(project_dir: Path, force: bool = False) -> dict[str, object]:
    """Fetch the CWC target series, store a measurement-only CSV, and audit it."""
    raw_dir = project_dir / "data" / "raw"
    metadata_dir = project_dir / "data" / "metadata"
    raw_dir.mkdir(parents=True, exist_ok=True)
    metadata_dir.mkdir(parents=True, exist_ok=True)
    target = raw_dir / OUTPUT_NAME
    manifest_path = metadata_dir / "download_manifest.json"

    if force or not target.exists() or target.stat().st_size == 0:
        station_static, station_geo = _find_station_metadata()
        observations = _read_observations()
        with target.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=CSV_FIELDS)
            writer.writeheader()
            writer.writerows(observations)
        retrieved_at = datetime.now(timezone.utc).isoformat()
        time_values = [str(row["timestamp"]) for row in observations if row["timestamp"]]
        metadata = {
            "agency": "Central Water Commission (CWC)",
            "dataset": "CWC Flood Forecast System station observations",
            "portal_url": BASE_URL + "/",
            "endpoint_url": BASE_URL + API_PATH,
            "station_endpoint_url": BASE_URL + STATION_API_PATH,
            "location_endpoint_url": BASE_URL + GEO_API_PATH,
            "request_filter": {
                "station_code": STATION_CODE,
                "datatype_code": STAGE_CODE,
            },
            "retrieved_at_utc": retrieved_at,
            "station": {
                "station_code": STATION_CODE,
                "name": station_geo.get("name"),
                "type": station_geo.get("type"),
                "latitude": station_geo.get("lat"),
                "longitude": station_geo.get("lon"),
                "warning_level_m": station_static.get("warningLevel"),
                "warning_effective_from": station_static.get("wlStartDate"),
                "danger_level_m": station_static.get("dangerLevel"),
                "danger_effective_from": station_static.get("dlStartDate"),
                "highest_reported_level_m": station_static.get("highestFlowLevel"),
                "highest_reported_level_date": station_static.get("highestFlowLevelDate"),
                "meteorological_subdivision": station_static.get("meteorologicalSubDivision"),
            },
            "observation_fields_preserved": CSV_FIELDS,
            "api_fields_omitted": [
                "userId",
                "clientIpAddress",
                "dataReceptionDate",
                "API class/type label",
            ],
            "record_count": len(observations),
            "first_source_timestamp": min(time_values) if time_values else None,
            "last_source_timestamp": max(time_values) if time_values else None,
            "unit_and_code_note": (
                "The CWC API does not publish a datatype-code dictionary in the response. "
                "HHS is treated as stage in metres after cross-checking its values against "
                "CWC's daily Neamatighat bulletin; see the project data report."
            ),
            "clock_note": "Source timestamps are retained as naive CWC clock values; no UTC conversion was applied.",
        }
        (metadata_dir / "cwc_ffs_neamatighat_metadata.json").write_text(
            json.dumps(metadata, indent=2), encoding="utf-8"
        )

    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else []
    manifest = [row for row in manifest if row.get("resource_id") != RESOURCE_ID]
    manifest.append(
        {
            "resource_id": RESOURCE_ID,
            "agency": "Central Water Commission (CWC)",
            "dataset": "CWC Flood Forecast System: Neamatighat stage history (HHS)",
            "source_url": BASE_URL + API_PATH,
            "portal_url": BASE_URL + "/",
            "local_file": target.name,
            "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
            "bytes": target.stat().st_size,
            "sha256": _sha256(target),
            "records": sum(1 for _ in target.open("r", encoding="utf-8")) - 1,
            "request_filter": f"station={STATION_CODE}; datatype={STAGE_CODE}",
        }
    )
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return {
        "file": target.name,
        "bytes": target.stat().st_size,
        "sha256": _sha256(target),
        "records": manifest[-1]["records"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Fetch a fresh station extract")
    args = parser.parse_args()
    project = Path(__file__).resolve().parents[1]
    print(json.dumps(collect_ffs_stage(project, force=args.refresh), indent=2))
