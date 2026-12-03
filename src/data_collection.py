"""Download public NWDP CSV resources without bypassing portal controls."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen


RESOURCES = {
    "assam_river_level_2021_2025": {
        "agency": "Assam Water Resources Department via NWDP/NWIC",
        "dataset": "River Water Level (Telemetry - Hourly), Assam Department",
        "url": "https://nwdp.nwic.gov.in/dataset/6273c426-32f9-4fdf-b67f-e4e7a46d8554/resource/51640870-5961-4696-b986-b744231f1c9f/download/rwl_tel_hr_assam_999_2021_2025.csv",
        "filename": "assam_river_level_2021_2025.csv",
    },
    "assam_river_level_2026_2030": {
        "agency": "Assam Water Resources Department via NWDP/NWIC",
        "dataset": "River Water Level (Telemetry - Hourly), Assam Department",
        "url": "https://nwdp.nwic.gov.in/dataset/6273c426-32f9-4fdf-b67f-e4e7a46d8554/resource/847f5630-f231-46c0-922d-0f2f379a5cb8/download/rwl_tel_hr_assam_999_2026_2030.csv",
        "filename": "assam_river_level_2026_2030.csv",
    },
    "assam_rainfall_2021_2025": {
        "agency": "Assam Water Resources Department via NWDP/NWIC",
        "dataset": "Rainfall (Telemetry Hourly), Assam Water Department",
        "url": "https://nwdp.nwic.gov.in/dataset/7c8adfd6-2f7e-4bcc-b23d-f22a815e4b3c/resource/ed78ae27-56c8-4f12-a843-0654ee3a696b/download/rainfall_tel_hr_assam_as_2021_2025.csv",
        "filename": "assam_rainfall_2021_2025.csv",
    },
    "assam_rainfall_2026_2030": {
        "agency": "Assam Water Resources Department via NWDP/NWIC",
        "dataset": "Rainfall (Telemetry Hourly), Assam Water Department",
        "url": "https://nwdp.nwic.gov.in/dataset/7c8adfd6-2f7e-4bcc-b23d-f22a815e4b3c/resource/e72d7889-0ab9-494f-8e6c-e5a85b71c9fb/download/rainfall_tel_hr_assam_as_2026_2030.csv",
        "filename": "assam_rainfall_2026_2030.csv",
    },
    "cwc_assam_rainfall_2021_2025": {
        "agency": "Central Water Commission via NWDP/NWIC",
        "dataset": "Rainfall (Telemetry - Hourly), CWC",
        "url": "https://nwdp.nwic.gov.in/dataset/792f0818-bedf-42ab-a119-dc7002ceb312/resource/1f77001d-77b2-4d2d-a5af-b20168b9d517/download/rainfall_tel_hr_cwc_as_2021_2025.csv",
        "filename": "cwc_assam_rainfall_2021_2025.csv",
    },
    "cwc_assam_rainfall_2026_2030": {
        "agency": "Central Water Commission via NWDP/NWIC",
        "dataset": "Rainfall (Telemetry - Hourly), CWC",
        "url": "https://nwdp.nwic.gov.in/dataset/792f0818-bedf-42ab-a119-dc7002ceb312/resource/f9dab5a8-4be1-4fa7-ba46-d08555a6653f/download/rainfall_tel_hr_cwc_as_2026_2030.csv",
        "filename": "cwc_assam_rainfall_2026_2030.csv",
    },
    "cwc_arunachal_discharge_1970_2025": {
        "agency": "Central Water Commission via NWDP/NWIC",
        "dataset": "River Discharge (Telemetry - Hourly), CWC",
        "url": "https://nwdp.nwic.gov.in/dataset/aee818d7-2cb6-4790-aa3c-126a72621170/resource/9c755c40-389e-4f5d-92c6-b936d28e51b3/download/river_discharge_tele_hr_cwc_ar_1970_2025.csv",
        "filename": "cwc_arunachal_discharge_1970_2025.csv",
    },
    "cwc_arunachal_discharge_2026_2030": {
        "agency": "Central Water Commission via NWDP/NWIC",
        "dataset": "River Discharge (Telemetry - Hourly), CWC",
        "url": "https://nwdp.nwic.gov.in/dataset/aee818d7-2cb6-4790-aa3c-126a72621170/resource/9a7feb81-191e-45df-b808-cd9523a97356/download/river_discharge_tele_hr_cwc_ar_2026_2030.csv",
        "filename": "cwc_arunachal_discharge_2026_2030.csv",
    },
    "cwc_minor_rivers_manual_stage_2021_2025": {
        "agency": "Central Water Commission via NWDP/NWIC",
        "dataset": "River Water Level (Manual - Hourly), CWC: Minor rivers draining into Myanmar and Bangladesh",
        "url": "https://nwdp.nwic.gov.in/dataset/d951a09c-6cf8-470e-be77-e80116f13d34/resource/94690581-fed1-4536-9d95-2fe358c5dcc9/download/rwl_manual_hr_cwc_28_2021_2025.csv",
        "filename": "cwc_minor_rivers_manual_2021_2025.csv",
    },
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_resources(raw_dir: Path, manifest_path: Path) -> list[dict[str, str | int]]:
    """Download the declared public CSV resources and write an audit manifest."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    existing = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else []
    declared_ids = set(RESOURCES)
    preserved_entries = [
        row for row in existing if row.get("resource_id") not in declared_ids
    ]
    manifest: list[dict[str, str | int]] = []
    for resource_id, info in RESOURCES.items():
        target = raw_dir / str(info["filename"])
        if not target.exists() or target.stat().st_size == 0:
            request = Request(str(info["url"]), headers={"User-Agent": "RiverGuardAI/0.1 (research data client)"})
            with urlopen(request, timeout=120) as response, target.open("wb") as output:
                while block := response.read(1024 * 1024):
                    output.write(block)
        manifest.append(
            {
                "resource_id": resource_id,
                "agency": str(info["agency"]),
                "dataset": str(info["dataset"]),
                "source_url": str(info["url"]),
                "local_file": target.name,
                "downloaded_at_utc": datetime.now(timezone.utc).isoformat(),
                "bytes": target.stat().st_size,
                "sha256": sha256(target),
            }
        )
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest.extend(preserved_entries)
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    project = Path(__file__).resolve().parents[1]
    rows = download_resources(project / "data" / "raw", project / "data" / "metadata" / "download_manifest.json")
    for row in rows:
        print(f"{row['local_file']}: {row['bytes']} bytes")
