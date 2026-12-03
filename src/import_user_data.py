"""Import a provider-issued level CSV through a documented, auditable contract."""

from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd


def import_level_csv(
    input_path: Path,
    project: Path,
    station: str,
    timestamp_column: str,
    level_column: str,
    unit: str,
    timezone_note: str,
    agency: str,
    source_url: str,
    rainfall_column: str | None = None,
) -> Path:
    if unit.strip().lower() not in {"m", "meter", "metre", "metres", "meters"}:
        raise ValueError("Stage must be supplied in metres. Convert only with a documented provider-approved conversion.")
    frame = pd.read_csv(input_path, low_memory=False)
    required_columns = {timestamp_column, level_column}
    if rainfall_column:
        required_columns.add(rainfall_column)
    missing = required_columns.difference(frame.columns)
    if missing:
        raise ValueError(f"Input is missing columns: {sorted(missing)}")
    out = pd.DataFrame(
        {
            "station": station.strip(),
            "timestamp": pd.to_datetime(frame[timestamp_column], errors="coerce", dayfirst=True),
            "level_m": pd.to_numeric(frame[level_column], errors="coerce"),
        }
    )
    if rainfall_column:
        out["rainfall_mm"] = pd.to_numeric(frame[rainfall_column], errors="coerce")
    if out["timestamp"].isna().any() or out["level_m"].isna().any():
        raise ValueError("Some timestamps or stage values could not be parsed; correct them before import.")
    if rainfall_column and out["rainfall_mm"].isna().any():
        raise ValueError("Some rainfall values could not be parsed; correct them before import.")
    if out.duplicated(["station", "timestamp"]).any():
        raise ValueError("Duplicate station/timestamp rows exist. Resolve them explicitly before import.")
    if not out["timestamp"].is_monotonic_increasing:
        out = out.sort_values("timestamp")
    external = project / "data" / "external"
    external.mkdir(parents=True, exist_ok=True)
    raw_copy = external / f"{input_path.stem}_original{input_path.suffix}"
    if input_path.resolve() != raw_copy.resolve():
        shutil.copy2(input_path, raw_copy)
    output = project / "data" / "processed" / "model_input.csv"
    output.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(output, index=False)
    metadata = {
        "station": station,
        "agency": agency,
        "source_url": source_url,
        "source_file": str(raw_copy.relative_to(project)),
        "unit": "m",
        "timestamp_column": timestamp_column,
        "timestamp_timezone_note": timezone_note,
        "imported_at_utc": datetime.now(timezone.utc).isoformat(),
        "records": len(out),
        "start": str(out.timestamp.min()),
        "end": str(out.timestamp.max()),
        "duplicates": 0,
    }
    (project / "data" / "metadata" / "user_level_import.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--station", required=True)
    parser.add_argument("--timestamp-column", default="timestamp")
    parser.add_argument("--level-column", default="level_m")
    parser.add_argument("--unit", default="m")
    parser.add_argument("--timezone-note", required=True)
    parser.add_argument("--agency", required=True)
    parser.add_argument("--source-url", required=True)
    parser.add_argument("--rainfall-column", help="Optional provider column for verified coincident rainfall in mm")
    args = parser.parse_args()
    project = Path(__file__).resolve().parents[1]
    print(import_level_csv(args.input, project, args.station, args.timestamp_column, args.level_column, args.unit, args.timezone_note, args.agency, args.source_url, args.rainfall_column))
