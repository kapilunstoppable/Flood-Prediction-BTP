"""Replay saved station forecasts. Run from the project root with python -m src.verify_release."""

import json
import pickle
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from .feature_engineering import build_feature_frame
from .forecasting import forecast_latest
from .model_evaluation import regression_metrics


def replay(model_path, metadata, frame, positions):
    features = frame[metadata["features"]]
    if model_path.suffix != ".keras":
        return metadata["model"].predict(features.iloc[positions])
    from tensorflow import keras
    model = keras.models.load_model(model_path, compile=False)
    scaled = metadata["scaler"].transform(features.to_numpy())
    windows = scaled[positions[:, None] + np.arange(-23, 1)]
    delta = model.predict(windows, batch_size=512, verbose=0).ravel()
    return frame.level_lag_0h_m.to_numpy()[positions] + delta


def main():
    root = Path(__file__).resolve().parents[1]
    results = root / "reports/model_results"
    manifest = json.loads((results / "training_status.json").read_text())
    scores = pd.read_csv(results / "metrics.csv")
    saved = pd.read_csv(results / "test_predictions.csv", parse_dates=["target_time"])
    source = pd.read_csv(root / "data/processed/model_input.csv", parse_dates=["timestamp"])
    source = source[source.station.eq(manifest["station"])].sort_values("timestamp")
    observed = source.set_index("timestamp").level_m
    assert observed.index.is_unique
    frame = build_feature_frame(source[source.timestamp >= "2024-01-01"])
    origin = frame.timestamp
    rows = []
    for score in scores.itertuples():
        group = saved[(saved.model == score.model) & (saved.horizon_hours == score.horizon_hours)]
        assert group.target_time.is_unique and len(group) == score.n
        actual = observed.reindex(group.target_time).to_numpy()
        np.testing.assert_allclose(actual, group.actual_m, rtol=0, atol=1e-5)
        for name in ("mae", "rmse", "r2"):
            metric = regression_metrics(actual, group.predicted_m)[name]
            np.testing.assert_allclose(metric, getattr(score, name), atol=2e-6, rtol=0)
        if not score.selected_by_validation:
            continue
        h = score.horizon_hours
        model_path = root / score.artifact
        with model_path.with_suffix(".pkl").open("rb") as stream:
            metadata = pickle.load(stream)
        target = frame[f"target_{h}h_m"]
        known = np.isfinite(frame[metadata["features"]]).all(axis=1)
        if model_path.suffix == ".keras":
            known = known.rolling(24).sum().eq(24)
        elif score.model == "Persistence":
            known = frame.level_lag_0h_m.notna()
        archived = frame[f"target_time_{h}h"].isin(group.target_time)
        later = (origin >= "2026-01-01") & known & target.notna()
        positions = np.flatnonzero(archived | later)
        values = pd.Series(replay(model_path, metadata, frame, positions), index=positions)
        assert np.isfinite(values).all()
        archived_positions = np.flatnonzero(archived)
        recorded = group.set_index("target_time").predicted_m.reindex(frame[f"target_time_{h}h"][archived])
        np.testing.assert_allclose(values.loc[archived_positions], recorded, atol=2e-5, rtol=0)
        # Exercise the dashboard's inference function using only rows up to this origin.
        pos = int(archived_positions[len(archived_positions) // 2])
        with TemporaryDirectory() as directory:
            sample_path = Path(directory) / "history.csv"
            source[source.timestamp.between(origin[pos]-pd.Timedelta(days=5), origin[pos])].to_csv(sample_path,index=False)
            point = forecast_latest(model_path, sample_path)
            assert pd.Timestamp(point["forecast_time"]) == frame.at[pos, f"target_time_{h}h"]
            np.testing.assert_allclose(point["predicted_level_m"], values[pos], atol=2e-5, rtol=0)
        for label, mask in (("holdout_after_fit_cutoff", archived & (origin > pd.Timestamp(score.validation_end))), ("2026_snapshot", later)):
            loc = np.flatnonzero(mask)
            assert len(loc)
            errors = values.loc[loc].to_numpy() - target.iloc[loc].to_numpy()
            baseline = frame.level_lag_0h_m.iloc[loc].to_numpy() - target.iloc[loc].to_numpy()
            danger = target.iloc[loc].to_numpy() >= 85.54
            rows.append(dict(period=label, hours=h, model=score.model, n=len(loc), mae_m=np.abs(errors).mean(),
                             persistence_mae_m=np.abs(baseline).mean(), rmse_m=np.sqrt(np.mean(errors**2)),
                             max_abs_m=np.abs(errors).max(), danger_n=danger.sum(),
                             danger_mae_m=np.abs(errors[danger]).mean() if danger.any() else None))
    table = pd.DataFrame(rows)
    table.to_csv(results / "release_validation.csv", index=False)
    print(table.to_string(index=False))


if __name__ == "__main__":
    main()
