"""Minimal SQLite persistence for provenance, stations, observations, and runs."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pandas as pd

from .flood_risk import Thresholds, classify_level


SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS data_sources (
  source_id TEXT PRIMARY KEY, agency TEXT NOT NULL, dataset TEXT NOT NULL,
  source_url TEXT NOT NULL, downloaded_at_utc TEXT, local_file TEXT,
  observation_start TEXT, observation_end TEXT, units TEXT, sha256 TEXT
);
CREATE TABLE IF NOT EXISTS stations (
  station_id TEXT PRIMARY KEY, station_name TEXT NOT NULL, river TEXT, district TEXT,
  latitude REAL, longitude REAL, warning_level_m REAL, danger_level_m REAL, hfl_m REAL,
  threshold_source TEXT, threshold_verified INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS observations (
  station_id TEXT NOT NULL, timestamp TEXT NOT NULL, variable TEXT NOT NULL,
  value REAL, unit TEXT, source_id TEXT, quality_flag TEXT,
  PRIMARY KEY (station_id, timestamp, variable),
  FOREIGN KEY (station_id) REFERENCES stations(station_id),
  FOREIGN KEY (source_id) REFERENCES data_sources(source_id)
);
CREATE TABLE IF NOT EXISTS model_runs (
  run_id TEXT PRIMARY KEY, station_id TEXT NOT NULL, model_name TEXT NOT NULL,
  horizon_hours INTEGER NOT NULL, train_end TEXT, validation_end TEXT,
  test_start TEXT, mae REAL, rmse REAL, r2 REAL, artifact_path TEXT,
  status TEXT NOT NULL, notes TEXT
);
CREATE TABLE IF NOT EXISTS forecasts (
  forecast_id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL,
  station_id TEXT NOT NULL, origin_time TEXT NOT NULL, forecast_time TEXT NOT NULL,
  horizon_hours INTEGER NOT NULL, predicted_level_m REAL, lower_m REAL, upper_m REAL,
  FOREIGN KEY (run_id) REFERENCES model_runs(run_id)
);
CREATE TABLE IF NOT EXISTS risk_assessments (
  forecast_id INTEGER PRIMARY KEY, category TEXT NOT NULL,
  warning_margin_m REAL, danger_margin_m REAL, threshold_source TEXT,
  FOREIGN KEY (forecast_id) REFERENCES forecasts(forecast_id)
);
"""


def initialize_database(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    try:
        connection.executescript(SCHEMA)
        station_columns = {row[1] for row in connection.execute("PRAGMA table_info(stations)")}
        if "hfl_m" not in station_columns:
            connection.execute("ALTER TABLE stations ADD COLUMN hfl_m REAL")
        connection.commit()
    finally:
        connection.close()


def _as_sql_value(value: object) -> object:
    if pd.isna(value):
        return None
    if hasattr(value, "item"):
        return value.item()
    return value


def persist_project_data(project: Path, database_path: Path | None = None) -> dict[str, int]:
    """Persist provenance, station inventory, observations, model scores and test forecasts."""
    database_path = database_path or project / "data" / "riverguard.sqlite"
    initialize_database(database_path)
    manifest_path = project / "data" / "metadata" / "download_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else []
    audit_path = project / "data" / "metadata" / "resource_audit.csv"
    audit = pd.read_csv(audit_path) if audit_path.exists() else pd.DataFrame()
    audit_by_file = {str(row["file"]): row for _, row in audit.iterrows()} if not audit.empty else {}
    inventory_path = project / "data" / "metadata" / "station_inventory.csv"
    inventory = pd.read_csv(inventory_path) if inventory_path.exists() else pd.DataFrame()
    thresholds_path = project / "data" / "metadata" / "station_thresholds.json"
    threshold_data = json.loads(thresholds_path.read_text(encoding="utf-8")) if thresholds_path.exists() else {}
    source_by_resource = {str(row["resource_id"]): row for row in manifest}
    source_id = "cwc_ffs_neamatighat_hhs"

    with sqlite3.connect(database_path) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        for source in manifest:
            audit_row = audit_by_file.get(str(source.get("local_file")), {})
            connection.execute(
                """INSERT INTO data_sources (source_id,agency,dataset,source_url,downloaded_at_utc,local_file,
                   observation_start,observation_end,units,sha256)
                   VALUES (?,?,?,?,?,?,?,?,?,?) ON CONFLICT(source_id) DO UPDATE SET
                   agency=excluded.agency,dataset=excluded.dataset,source_url=excluded.source_url,
                   downloaded_at_utc=excluded.downloaded_at_utc,local_file=excluded.local_file,
                   observation_start=excluded.observation_start,observation_end=excluded.observation_end,
                   units=excluded.units,sha256=excluded.sha256""",
                (
                    str(source.get("resource_id")), source.get("agency"), source.get("dataset"),
                    source.get("source_url"), source.get("downloaded_at_utc"), source.get("local_file"),
                    _as_sql_value(audit_row.get("start")), _as_sql_value(audit_row.get("end")),
                    _as_sql_value(audit_row.get("unit")), source.get("sha256"),
                ),
            )

        for _, station in inventory.iterrows():
            station_name = str(station.get("station_name", station.get("station", "")))
            if not station_name:
                continue
            official = threshold_data.get("stations", {}).get(station_name, {})
            warning = _as_sql_value(station.get("warning_m"))
            danger = _as_sql_value(station.get("danger_m"))
            hfl = _as_sql_value(station.get("hfl_m"))
            warning = official.get("warning", warning)
            danger = official.get("danger", danger)
            threshold_source = station.get("threshold_source")
            if official:
                threshold_source = threshold_data.get("source")
            verified = int(danger is not None and bool(official or threshold_source))
            connection.execute(
                """INSERT INTO stations (station_id,station_name,river,district,latitude,longitude,
                   warning_level_m,danger_level_m,hfl_m,threshold_source,threshold_verified)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(station_id) DO UPDATE SET
                   station_name=excluded.station_name,river=excluded.river,district=excluded.district,
                   latitude=excluded.latitude,longitude=excluded.longitude,warning_level_m=excluded.warning_level_m,
                   danger_level_m=excluded.danger_level_m,hfl_m=excluded.hfl_m,threshold_source=excluded.threshold_source,
                   threshold_verified=excluded.threshold_verified""",
                (
                    station_name, station_name, _as_sql_value(station.get("river")), _as_sql_value(station.get("district")),
                    _as_sql_value(station.get("latitude")), _as_sql_value(station.get("longitude")),
                    warning, danger, official.get("hfl", hfl), _as_sql_value(threshold_source), verified,
                ),
            )

        model_input_path = project / "data" / "processed" / "model_input.csv"
        observation_count = 0
        if model_input_path.exists() and source_id in source_by_resource:
            model_input = pd.read_csv(model_input_path, parse_dates=["timestamp"])
            model_input = model_input.loc[model_input.station.astype(str) == "Neamatighat"]
            rows = [
                ("Neamatighat", pd.Timestamp(row.timestamp).isoformat(), "stage", float(row.level_m), "m", source_id, "CWC_FFS_dataValue; validated value unavailable")
                for row in model_input.itertuples(index=False)
                if pd.notna(row.level_m)
            ]
            connection.executemany(
                "INSERT OR REPLACE INTO observations (station_id,timestamp,variable,value,unit,source_id,quality_flag) VALUES (?,?,?,?,?,?,?)",
                rows,
            )
            observation_count = len(rows)

        metrics_path = project / "reports" / "model_results" / "metrics.csv"
        predictions_path = project / "reports" / "model_results" / "test_predictions.csv"
        forecast_count = 0
        if metrics_path.exists() and predictions_path.exists():
            metrics = pd.read_csv(metrics_path)
            predictions = pd.read_csv(predictions_path, parse_dates=["target_time"])
            station_id = str(metrics.station.iloc[0]) if not metrics.empty else "Neamatighat"
            station_thresholds = threshold_data.get("stations", {}).get(station_id, {})
            risk_thresholds = Thresholds(
                warning_m=station_thresholds.get("warning"), danger_m=station_thresholds.get("danger"),
                source=threshold_data.get("source"), verified_for_station=bool(station_thresholds.get("danger") is not None),
            )
            for _, score in metrics.iterrows():
                model_name = str(score.model)
                horizon = int(score.horizon_hours)
                run_id = f"{station_id}:{horizon}h:{model_name}"
                group = predictions.loc[(predictions.horizon_hours == horizon) & (predictions.model == model_name)]
                test_start = group.target_time.min().isoformat() if not group.empty else None
                notes = "Selected by validation." if bool(score.selected_by_validation) else "Candidate scored on shared chronological test samples."
                connection.execute(
                    """INSERT INTO model_runs (run_id,station_id,model_name,horizon_hours,train_end,validation_end,
                       test_start,mae,rmse,r2,artifact_path,status,notes) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
                       ON CONFLICT(run_id) DO UPDATE SET train_end=excluded.train_end,validation_end=excluded.validation_end,
                       test_start=excluded.test_start,mae=excluded.mae,rmse=excluded.rmse,r2=excluded.r2,
                       artifact_path=excluded.artifact_path,status=excluded.status,notes=excluded.notes""",
                    (
                        run_id, station_id, model_name, horizon, score.get("train_end"), score.get("validation_end"),
                        test_start, _as_sql_value(score.get("mae")), _as_sql_value(score.get("rmse")), _as_sql_value(score.get("r2")),
                        _as_sql_value(score.get("artifact")), "complete", notes,
                    ),
                )
                connection.execute(
                    "DELETE FROM risk_assessments WHERE forecast_id IN (SELECT forecast_id FROM forecasts WHERE run_id=?)",
                    (run_id,),
                )
                connection.execute("DELETE FROM forecasts WHERE run_id=?", (run_id,))
                group = group.sort_values("target_time")
                forecast_rows = [
                    (
                        run_id, station_id, (pd.Timestamp(row.target_time) - pd.to_timedelta(horizon, unit="h")).isoformat(),
                        pd.Timestamp(row.target_time).isoformat(), horizon, float(row.predicted_m), None, None,
                    )
                    for row in group.itertuples(index=False)
                ]
                connection.executemany(
                    "INSERT INTO forecasts (run_id,station_id,origin_time,forecast_time,horizon_hours,predicted_level_m,lower_m,upper_m) VALUES (?,?,?,?,?,?,?,?)",
                    forecast_rows,
                )
                forecast_count += len(forecast_rows)
                stored = connection.execute(
                    "SELECT forecast_id,predicted_level_m FROM forecasts WHERE run_id=? ORDER BY forecast_time",
                    (run_id,),
                ).fetchall()
                risk_rows = []
                for forecast_id, predicted_level in stored:
                    assessment = classify_level(float(predicted_level), risk_thresholds)
                    risk_rows.append((forecast_id, assessment["category"], assessment["difference_to_warning_m"], assessment["difference_to_danger_m"], risk_thresholds.source))
                connection.executemany(
                    "INSERT OR REPLACE INTO risk_assessments (forecast_id,category,warning_margin_m,danger_margin_m,threshold_source) VALUES (?,?,?,?,?)",
                    risk_rows,
                )

        return {
            "data_sources": len(manifest),
            "stations": len(inventory),
            "observations": observation_count,
            "model_runs": int(len(metrics)) if metrics_path.exists() else 0,
            "test_forecasts": forecast_count,
        }


def persist_live_forecasts(
    database_path: Path,
    station_id: str,
    forecasts: list[dict[str, object]],
    thresholds: Thresholds,
) -> int:
    """Upsert current point forecasts and their threshold assessment rows."""
    initialize_database(database_path)
    saved = 0
    connection = sqlite3.connect(database_path)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        with connection:
            connection.execute(
                "INSERT OR IGNORE INTO stations (station_id,station_name,warning_level_m,danger_level_m,threshold_source,threshold_verified) VALUES (?,?,?,?,?,?)",
                (station_id, station_id, thresholds.warning_m, thresholds.danger_m, thresholds.source, int(thresholds.verified_for_station)),
            )
            for forecast in forecasts:
                incomplete = forecast.get("incomplete_history") is True and forecast.get("origin_time") is not None
                if not incomplete and (forecast.get("status") != "ok" or forecast.get("predicted_level_m") is None):
                    continue
                model_name = str(forecast["model"])
                horizon = int(forecast["horizon_hours"])
                run_id = f"{station_id}:{horizon}h:{model_name}"
                origin_time = str(forecast["origin_time"])
                connection.execute(
                    "DELETE FROM risk_assessments WHERE forecast_id IN (SELECT forecast_id FROM forecasts WHERE run_id=? AND origin_time=? AND horizon_hours=?)",
                    (run_id, origin_time, horizon),
                )
                connection.execute(
                    "DELETE FROM forecasts WHERE run_id=? AND origin_time=? AND horizon_hours=?",
                    (run_id, origin_time, horizon),
                )
                if incomplete:
                    continue
                forecast_time = str(forecast["forecast_time"])
                connection.execute(
                    "INSERT OR IGNORE INTO model_runs (run_id,station_id,model_name,horizon_hours,status,notes) VALUES (?,?,?,?,?,?)",
                    (run_id, station_id, model_name, horizon, "forecast_ready", "Validation-selected model; current point forecast."),
                )
                cursor = connection.execute(
                    "INSERT INTO forecasts (run_id,station_id,origin_time,forecast_time,horizon_hours,predicted_level_m,lower_m,upper_m) VALUES (?,?,?,?,?,?,?,?)",
                    (run_id, station_id, origin_time, forecast_time, horizon, float(forecast["predicted_level_m"]), None, None),
                )
                risk = classify_level(float(forecast["predicted_level_m"]), thresholds)
                connection.execute(
                    "INSERT INTO risk_assessments (forecast_id,category,warning_margin_m,danger_margin_m,threshold_source) VALUES (?,?,?,?,?)",
                    (cursor.lastrowid, risk["category"], risk["difference_to_warning_m"], risk["difference_to_danger_m"], thresholds.source),
                )
                saved += 1
    finally:
        connection.close()
    return saved


if __name__ == "__main__":
    project = Path(__file__).resolve().parents[1]
    print(json.dumps(persist_project_data(project), indent=2))
