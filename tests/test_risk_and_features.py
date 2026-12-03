from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timedelta
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import numpy as np

from src.data_preprocessing import process_ffs_stage, process_resource
from src.data_collection import download_resources
from src.eda import monthly_rainfall_summary, rainfall_stage_lag_correlations
from src.feature_engineering import build_feature_frame
from src.flood_risk import Thresholds, classify_level, first_threshold_crossing
from src.forecasting import latest_lstm_window
from src.import_user_data import import_level_csv
from src.lstm_model import restore_stage_levels, stage_delta_targets
from src.model_evaluation import PersistenceRegressor, chronological_masks, regression_metrics, threshold_event_metrics
from src.database import initialize_database, persist_live_forecasts


class FloodRiskTests(unittest.TestCase):
    def setUp(self):
        self.thresholds = Thresholds(warning_m=10.0, danger_m=12.0, watch_m=8.0, source="test fixture", verified_for_station=True)

    def test_below_warning_is_normal(self):
        self.assertEqual(classify_level(7.99, self.thresholds)["category"], "NORMAL")

    def test_watch_boundary(self):
        self.assertEqual(classify_level(8.0, self.thresholds)["category"], "WATCH")

    def test_warning_boundary_is_inclusive(self):
        self.assertEqual(classify_level(10.0, self.thresholds)["category"], "WARNING")

    def test_danger_boundary_is_inclusive(self):
        self.assertEqual(classify_level(12.0, self.thresholds)["category"], "DANGER")

    def test_unverified_threshold_never_emits_normal(self):
        unresolved = Thresholds(10.0, 12.0, verified_for_station=False)
        self.assertEqual(classify_level(2.0, unresolved)["category"], "UNCONFIGURED")

    def test_first_danger_crossing(self):
        start = datetime(2024, 1, 1)
        values = [(start + timedelta(hours=i), level) for i, level in enumerate((9.0, 11.0, 12.0, 13.0))]
        self.assertEqual(first_threshold_crossing(values, self.thresholds), start + timedelta(hours=2))

    def test_first_warning_crossing(self):
        start = datetime(2024, 1, 1)
        values = [(start + timedelta(hours=i), level) for i, level in enumerate((8.0, 9.5, 10.0))]
        self.assertEqual(first_threshold_crossing(values, self.thresholds, threshold="warning"), start + timedelta(hours=2))


class FeatureEngineeringTests(unittest.TestCase):
    def test_missing_required_columns_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "timestamp and level_m"):
            build_feature_frame(pd.DataFrame({"timestamp": ["2024-01-01"]}))

    def test_future_target_does_not_change_origin_features(self):
        timestamps = pd.date_range("2024-01-01", periods=32, freq="h")
        frame = pd.DataFrame({"timestamp": timestamps, "level_m": range(32)})
        first = build_feature_frame(frame)
        altered = frame.copy()
        altered.loc[altered.timestamp == timestamps[25], "level_m"] = 9999
        second = build_feature_frame(altered)
        origin = pd.Timestamp("2024-01-02 00:00")
        a = first.loc[first.timestamp == origin].iloc[0]
        b = second.loc[second.timestamp == origin].iloc[0]
        feature_columns = [c for c in first.columns if not c.startswith("target_") and c != "timestamp"]
        self.assertEqual(a[feature_columns].to_dict(), b[feature_columns].to_dict())

    def test_target_is_exact_horizon_ahead(self):
        timestamps = pd.date_range("2024-01-01", periods=30, freq="h")
        frame = pd.DataFrame({"timestamp": timestamps, "level_m": range(30)})
        result = build_feature_frame(frame, horizons=(3,))
        row = result.loc[result.timestamp == timestamps[2]].iloc[0]
        self.assertEqual(row["target_3h_m"], 5)

    def test_rainfall_rolling_sum_and_max_use_only_prior_hours(self):
        timestamps = pd.date_range("2024-01-01", periods=32, freq="h")
        frame = pd.DataFrame({"timestamp": timestamps, "level_m": range(32), "rainfall_mm": range(32)})
        result = build_feature_frame(frame, rainfall_column="rainfall_mm", horizons=(1,))
        row = result.loc[result.timestamp == timestamps[10]].iloc[0]
        self.assertEqual(row["rain_sum_6h_mm"], 39.0)
        self.assertEqual(row["rain_max_6h_mm"], 9.0)


class ExploratoryDataTests(unittest.TestCase):
    def test_all_missing_monthly_rainfall_does_not_become_zero(self):
        rain = pd.DataFrame(
            {
                "Station": ["Gauge A", "Gauge A", "Gauge A"],
                "timestamp": pd.to_datetime(["2024-01-01", "2024-01-02", "2024-02-01"]),
                "Telemetry Hourly Rainfall (mm)": [None, None, 2.5],
            }
        )
        result = monthly_rainfall_summary(rain).set_index("month")
        self.assertTrue(pd.isna(result.loc[1, "recorded_sum"]))
        self.assertEqual(result.loc[1, "valid_count"], 0)
        self.assertEqual(result.loc[2, "recorded_sum"], 2.5)

    def test_lag_analysis_matches_exact_hour_pairs(self):
        timestamps = pd.date_range("2024-06-01", periods=41, freq="h")
        rainfall = np.arange(40, dtype=float) % 7
        levels = np.concatenate(([0.0], np.cumsum(rainfall)))
        result = rainfall_stage_lag_correlations(
            pd.DataFrame({"timestamp": timestamps, "level_m": levels}),
            pd.DataFrame({"timestamp": timestamps[:-1], "rainfall_mm": rainfall}),
            lags=range(1, 2),
            min_pairs=10,
        )
        self.assertEqual(result.loc[0, "pair_count"], 40)
        self.assertAlmostEqual(result.loc[0, "pearson_r"], 1.0)

    def test_lag_analysis_keeps_missing_rainfall_unavailable(self):
        timestamps = pd.date_range("2024-06-01", periods=40, freq="h")
        result = rainfall_stage_lag_correlations(
            pd.DataFrame({"timestamp": timestamps, "level_m": np.arange(40, dtype=float)}),
            pd.DataFrame({"timestamp": timestamps, "rainfall_mm": [np.nan] * 40}),
            lags=range(1, 2),
        )
        self.assertEqual(result.loc[0, "pair_count"], 0)
        self.assertTrue(pd.isna(result.loc[0, "pearson_r"]))


class LSTMTargetTests(unittest.TestCase):
    def test_stage_delta_round_trip_preserves_absolute_levels(self):
        targets = pd.Series([81.9, 82.1, 83.0], dtype=float).to_numpy()
        origins = pd.Series([81.8, 82.2, 82.5], dtype=float).to_numpy()
        deltas = stage_delta_targets(targets, origins)
        restored = restore_stage_levels(deltas, origins)
        self.assertTrue(np.allclose(restored, targets))

    def test_lstm_window_must_end_at_latest_observation(self):
        timestamps = pd.date_range("2024-01-01", periods=25, freq="h")
        frame = pd.DataFrame(
            {
                "timestamp": timestamps,
                "level_lag_0h_m": np.arange(25, dtype=float),
                "feature": np.arange(25, dtype=float),
            }
        )
        frame.loc[24, "feature"] = np.nan
        with self.assertRaisesRegex(ValueError, "no stale forecast"):
            latest_lstm_window(frame, ["level_lag_0h_m", "feature"])

    def test_lstm_window_returns_latest_complete_24_rows(self):
        timestamps = pd.date_range("2024-01-01", periods=25, freq="h")
        frame = pd.DataFrame(
            {
                "timestamp": timestamps,
                "level_lag_0h_m": np.arange(25, dtype=float),
                "feature": np.arange(25, dtype=float),
            }
        )
        latest, window = latest_lstm_window(frame, ["level_lag_0h_m", "feature"])
        self.assertEqual(latest["timestamp"], timestamps[-1])
        self.assertEqual(len(window), 24)


class PreprocessingTests(unittest.TestCase):
    def test_duplicate_hour_reduces_by_median_and_does_not_fill_gap(self):
        raw = """Station,Data Acquisition Time,River Water Level Telemetry Hourly (meter),Latitude,Longitude,River,District
Gauge A,01-01-2024 00:00,2.0,26.0,92.0,River A,District A
Gauge A,01-01-2024 00:00,4.0,26.0,92.0,River A,District A
Gauge A,01-01-2024 02:00,8.0,26.0,92.0,River A,District A
"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "levels.csv"
            path.write_text(raw, encoding="utf-8")
            processed = process_resource(path, "level")
        self.assertEqual(len(processed), 2)
        self.assertEqual(processed.iloc[0]["level_value"], 3.0)
        self.assertEqual(processed.iloc[0]["raw_sample_count"], 2)
        self.assertNotIn(pd.Timestamp("2024-01-01 01:00"), set(processed.timestamp))

    def test_manual_stage_schema_uses_hourly_median_and_preserves_gaps(self):
        raw = """Station,Data Acquisition Time,River Water Level Manual Hourly (meter),Latitude,Longitude,River,District
Gauge B,01-01-2024 00:10,2.0,26.0,92.0,River B,District B
Gauge B,01-01-2024 00:40,4.0,26.0,92.0,River B,District B
Gauge B,01-01-2024 02:00,8.0,26.0,92.0,River B,District B
"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "manual_levels.csv"
            path.write_text(raw, encoding="utf-8")
            processed = process_resource(path, "manual_level")
        self.assertEqual(processed.iloc[0]["manual_level_value"], 3.0)
        self.assertEqual(processed.iloc[0]["raw_sample_count"], 2)
        self.assertNotIn(pd.Timestamp("2024-01-01 01:00"), set(processed.timestamp))

    def test_missing_rainfall_stays_missing_in_hourly_sum(self):
        raw = """Station,Data Acquisition Time,Telemetry Hourly Rainfall (mm)
Gauge C,01-01-2024 00:00,
Gauge C,01-01-2024 00:20,
"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rain.csv"
            path.write_text(raw, encoding="utf-8")
            processed = process_resource(path, "rainfall")
        self.assertTrue(pd.isna(processed.iloc[0]["rainfall_value"]))
        self.assertEqual(processed.iloc[0]["valid_value_count"], 0)

    def test_cwc_ffs_stage_uses_validated_value_and_preserves_gaps(self):
        raw = """station_code,timestamp,datatype_code,data_value,data_validated_value
019-UBDDIB,2024-01-01T00:05:00,HHS,2.0,
019-UBDDIB,2024-01-01T00:45:00,HHS,4.0,5.0
019-UBDDIB,2024-01-01T02:00:00,HHS,8.0,
"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ffs.csv"
            path.write_text(raw, encoding="utf-8")
            processed = process_ffs_stage(path)
        self.assertEqual(len(processed), 2)
        self.assertEqual(processed.iloc[0]["level_m"], 3.5)
        self.assertEqual(processed.iloc[0]["validated_value_count"], 1)
        self.assertNotIn(pd.Timestamp("2024-01-01 01:00"), set(processed.timestamp))


class ChronologicalSplitTests(unittest.TestCase):
    def test_split_is_ordered_and_disjoint(self):
        times = pd.Series(pd.date_range("2024-01-01", periods=100, freq="h"))
        train, validation, test, train_cut, validation_cut = chronological_masks(times)
        self.assertTrue((times[train].max() <= train_cut))
        self.assertTrue((times[validation].min() > train_cut))
        self.assertTrue((times[test].min() > validation_cut))
        self.assertFalse((train & validation).any())

    def test_threshold_event_metrics_count_misses_and_false_alarms(self):
        actual = np.array([10.0, 9.0, 11.0, 8.0])
        predicted = np.array([12.0, 10.5, 10.0, 7.0])
        result = threshold_event_metrics(actual, predicted, 10.0, prefix="warning")
        self.assertEqual((result["warning_tp"], result["warning_fp"]), (2, 1))
        self.assertEqual((result["warning_fn"], result["warning_tn"]), (0, 1))
        self.assertAlmostEqual(result["warning_precision"], 2 / 3)
        self.assertEqual(result["warning_recall"], 1.0)

    def test_regression_metrics_omit_datum_dependent_mape(self):
        result = regression_metrics(np.array([84.0, 85.0]), np.array([84.1, 84.8]))
        self.assertAlmostEqual(result["mae"], 0.15)
        self.assertNotIn("mape", result)


class BaselineAndImportTests(unittest.TestCase):
    def test_download_resource_writes_declared_bytes_and_hash(self):
        resources = {
            "fixture": {
                "agency": "Test agency",
                "dataset": "Fixture CSV",
                "url": "https://example.test/data.csv",
                "filename": "fixture.csv",
            }
        }
        with tempfile.TemporaryDirectory() as directory:
            raw = Path(directory) / "raw"
            manifest = Path(directory) / "metadata" / "manifest.json"
            with patch("src.data_collection.RESOURCES", resources), patch(
                "src.data_collection.urlopen", return_value=BytesIO(b"time,value\n2024-01-01,1\n")
            ):
                rows = download_resources(raw, manifest)
            self.assertEqual((raw / "fixture.csv").read_bytes(), b"time,value\n2024-01-01,1\n")
            self.assertEqual(rows[0]["sha256"], "ed3681fc7add6df703c731def219f6bf96521b679bfbb072c5e5599a08106224")

    def test_persistence_prediction_carries_latest_stage(self):
        model = PersistenceRegressor()
        x = pd.DataFrame({"level_lag_0h_m": [2.5, 4.0]})
        model.fit(x, pd.Series([3.0, 5.0]))
        self.assertEqual(model.predict(x).tolist(), [2.5, 4.0])

    def test_import_maps_optional_verified_rainfall_column(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory) / "project"
            source = Path(directory) / "provider.csv"
            project.mkdir()
            (project / "data" / "metadata").mkdir(parents=True)
            (project / "data" / "processed").mkdir(parents=True)
            source.write_text(
                "time,stage,rain\n01-01-2024 00:00,10.5,1.2\n01-01-2024 01:00,10.6,0.0\n",
                encoding="utf-8",
            )
            output = import_level_csv(
                source, project, "Gauge A", "time", "stage", "m", "provider local clock", "CWC", "https://example.test", "rain"
            )
            imported = pd.read_csv(output)
        self.assertEqual(imported["rainfall_mm"].tolist(), [1.2, 0.0])

    def test_database_initializes_all_required_tables(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "riverguard.sqlite"
            initialize_database(path)
            import sqlite3

            connection = sqlite3.connect(path)
            try:
                tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            finally:
                connection.close()
        self.assertTrue({"data_sources", "stations", "observations", "model_runs", "forecasts", "risk_assessments"}.issubset(tables))

    def test_live_forecast_and_risk_are_upserted(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "riverguard.sqlite"
            thresholds = Thresholds(warning_m=10.0, danger_m=12.0, source="test", verified_for_station=True)
            forecasts = [{
                "status": "ok", "horizon_hours": 3, "model": "Linear Regression",
                "origin_time": "2024-01-01T00:00:00", "forecast_time": "2024-01-01T03:00:00",
                "predicted_level_m": 10.5,
            }]
            self.assertEqual(persist_live_forecasts(path, "Gauge A", forecasts, thresholds), 1)
            self.assertEqual(persist_live_forecasts(path, "Gauge A", forecasts, thresholds), 1)
            import sqlite3

            connection = sqlite3.connect(path)
            try:
                self.assertEqual(connection.execute("SELECT count(*) FROM forecasts").fetchone()[0], 1)
                self.assertEqual(connection.execute("SELECT category FROM risk_assessments").fetchone()[0], "WARNING")
                failed = dict(forecasts[0], status="missing history", predicted_level_m=None, incomplete_history=True)
                self.assertEqual(persist_live_forecasts(path, "Gauge A", [failed], thresholds), 0)
                self.assertEqual(connection.execute("SELECT count(*) FROM forecasts").fetchone()[0], 0)
                self.assertEqual(connection.execute("SELECT count(*) FROM risk_assessments").fetchone()[0], 0)
            finally:
                connection.close()


if __name__ == "__main__":
    unittest.main()
