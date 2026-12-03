"""Tune and evaluate direct-horizon models after the stage series is reviewed."""

from __future__ import annotations

import json
import os
import pickle
import re
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from .feature_engineering import HORIZONS, build_feature_frame
from .lstm_model import build_lstm, make_sequences, restore_stage_levels, stage_delta_targets
from .model_evaluation import PersistenceRegressor, chronological_masks, regression_metrics, threshold_event_metrics


def _save_status(project: Path, status: dict[str, object]) -> None:
    result_dir = project / "reports" / "model_results"
    result_dir.mkdir(parents=True, exist_ok=True)
    (result_dir / "training_status.json").write_text(json.dumps(status, indent=2), encoding="utf-8")


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")


def _threshold_scores(
    actual: np.ndarray,
    predicted: np.ndarray,
    warning_threshold: float | None,
    danger_threshold: float | None,
) -> dict[str, object]:
    scores: dict[str, object] = {}
    if warning_threshold is not None:
        high_water = np.asarray(actual, dtype=float) >= warning_threshold
        scores["high_water_n"] = int(high_water.sum())
        scores["high_water_mae"] = (
            float(np.mean(np.abs(np.asarray(actual)[high_water] - np.asarray(predicted)[high_water])))
            if high_water.any()
            else None
        )
        scores.update(threshold_event_metrics(actual, predicted, warning_threshold, prefix="warning"))
    if danger_threshold is not None:
        danger_events = np.asarray(actual, dtype=float) >= danger_threshold
        scores["danger_level_n"] = int(danger_events.sum())
        scores["danger_level_mae"] = (
            float(np.mean(np.abs(np.asarray(actual)[danger_events] - np.asarray(predicted)[danger_events])))
            if danger_events.any()
            else None
        )
        scores.update(threshold_event_metrics(actual, predicted, danger_threshold, prefix="danger"))
    return scores


def _model_grid() -> dict[str, list[tuple[object, dict[str, object]]]]:
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LinearRegression
    from sklearn.pipeline import make_pipeline

    grid: dict[str, list[tuple[object, dict[str, object]]]] = {
        "Persistence": [(PersistenceRegressor(), {"strategy": "carry_forward_last_level"})],
        "Linear Regression": [(make_pipeline(SimpleImputer(strategy="median"), LinearRegression()), {})],
        "Random Forest": [],
    }
    for params in (
        {"n_estimators": 200, "max_depth": None, "min_samples_leaf": 2, "max_features": 1.0},
        {"n_estimators": 400, "max_depth": 20, "min_samples_leaf": 4, "max_features": 0.8},
    ):
        estimator = make_pipeline(
            SimpleImputer(strategy="median"),
            RandomForestRegressor(random_state=42, n_jobs=-1, **params),
        )
        grid["Random Forest"].append((estimator, params))
    try:
        from xgboost import XGBRegressor

        grid["XGBoost"] = []
        for params in (
            {"n_estimators": 300, "max_depth": 3, "learning_rate": 0.05},
            {"n_estimators": 500, "max_depth": 4, "learning_rate": 0.03},
        ):
            estimator = make_pipeline(
                SimpleImputer(strategy="median"),
                XGBRegressor(
                    objective="reg:squarederror",
                    random_state=42,
                    subsample=0.85,
                    colsample_bytree=0.85,
                    n_jobs=-1,
                    **params,
                ),
            )
            grid["XGBoost"].append((estimator, params))
    except ImportError:
        pass
    return grid


def _build_lstm_sequence_data(
    feature_frame: pd.DataFrame,
    feature_columns: list[str],
    target_column: str,
    target_time_column: str,
) -> dict[str, object]:
    x_values = feature_frame[feature_columns].to_numpy(dtype=float)
    y_values = pd.to_numeric(feature_frame[target_column], errors="coerce").to_numpy(dtype=float)
    x_seq, y_absolute, endpoints = make_sequences(x_values, y_values, sequence_length=24)
    return {
        "x_seq": x_seq,
        "y_absolute": y_absolute,
        "endpoints": endpoints,
        "origin_times": pd.to_datetime(feature_frame.iloc[endpoints]["timestamp"]).reset_index(drop=True),
        "target_times": pd.to_datetime(feature_frame.iloc[endpoints][target_time_column]).reset_index(drop=True),
    }


def _lstm_validation(
    feature_frame: pd.DataFrame,
    feature_columns: list[str],
    target_column: str,
    target_time_column: str,
    train_cut: pd.Timestamp,
    validation_cut: pd.Timestamp,
    period_start: pd.Timestamp,
    period_end: pd.Timestamp,
    sequence_data: dict[str, object] | None = None,
) -> dict[str, object] | None:
    try:
        import tensorflow as tf
        from sklearn.preprocessing import StandardScaler
    except ImportError:
        return None
    sequence_data = sequence_data or _build_lstm_sequence_data(
        feature_frame, feature_columns, target_column, target_time_column
    )
    x_seq = sequence_data["x_seq"]
    y_absolute = sequence_data["y_absolute"]
    endpoints = sequence_data["endpoints"]
    if len(endpoints) == 0:
        return None
    target_times = sequence_data["target_times"]
    period_mask = ((target_times >= period_start) & (target_times < period_end)).to_numpy()
    x_seq = x_seq[period_mask]
    y_absolute = y_absolute[period_mask]
    endpoints = endpoints[period_mask]
    target_times = target_times.loc[period_mask].reset_index(drop=True)
    origin_column = feature_columns.index("level_lag_0h_m")
    origin_levels = x_seq[:, -1, origin_column]
    y_delta = stage_delta_targets(y_absolute, origin_levels)
    train_mask = (target_times <= train_cut).to_numpy()
    origin_times = sequence_data["origin_times"].loc[period_mask].reset_index(drop=True)
    validation_mask = ((origin_times > train_cut) & (target_times <= validation_cut)).to_numpy()
    if train_mask.sum() < 100 or validation_mask.sum() < 20:
        return None
    scaler = StandardScaler()
    scaler.fit(x_seq[train_mask].reshape(-1, x_seq.shape[-1]))
    x_scaled = scaler.transform(x_seq.reshape(-1, x_seq.shape[-1])).reshape(x_seq.shape)
    tf.keras.utils.set_random_seed(42)
    model = build_lstm((x_scaled.shape[1], x_scaled.shape[2]))
    callback = tf.keras.callbacks.EarlyStopping(monitor="val_loss", patience=3, restore_best_weights=True)
    history = model.fit(
        x_scaled[train_mask], y_delta[train_mask],
        validation_data=(x_scaled[validation_mask], y_delta[validation_mask]),
        epochs=12, batch_size=512, shuffle=False, callbacks=[callback], verbose=0,
    )
    predicted_delta = model.predict(x_scaled[validation_mask], verbose=0).reshape(-1)
    prediction = restore_stage_levels(predicted_delta, origin_levels[validation_mask])
    score = regression_metrics(y_absolute[validation_mask], prediction)
    best_epoch = int(np.argmin(history.history["val_loss"]) + 1)
    return {
        "validation_mae": score["mae"],
        "validation_metrics": score,
        "best_epoch": best_epoch,
        "model": model,
        "scaler": scaler,
        "sequences": (x_seq, y_absolute, y_delta, origin_levels, endpoints, target_times),
    }


def _fit_lstm_final(
    project: Path,
    station: str,
    horizon: int,
    feature_columns: list[str],
    best: dict[str, object],
    train_cut: pd.Timestamp,
    validation_cut: pd.Timestamp,
    threshold: float | None,
    danger_threshold: float | None,
    save_artifact: bool = True,
) -> tuple[dict[str, object], list[dict[str, object]], dict[str, object]]:
    import tensorflow as tf
    from sklearn.preprocessing import StandardScaler

    x_seq, y_absolute, y_delta, origin_levels, endpoints, target_times = best["sequences"]
    times = pd.Series(target_times)
    fit_mask = (times <= validation_cut).to_numpy()
    test_mask = ((times - pd.Timedelta(hours=horizon)) > validation_cut).to_numpy()
    scaler = StandardScaler().fit(x_seq[fit_mask].reshape(-1, x_seq.shape[-1]))
    x_scaled = scaler.transform(x_seq.reshape(-1, x_seq.shape[-1])).reshape(x_seq.shape)
    tf.keras.utils.set_random_seed(42)
    model = build_lstm((x_scaled.shape[1], x_scaled.shape[2]), horizon=horizon)
    model.fit(x_scaled[fit_mask], y_delta[fit_mask], epochs=int(best["best_epoch"]), batch_size=512, shuffle=False, verbose=0)
    predicted_delta = model.predict(x_scaled[test_mask], verbose=0).reshape(-1)
    pred = restore_stage_levels(predicted_delta, origin_levels[test_mask])
    actual = y_absolute[test_mask]
    test_times = times[test_mask]
    metrics = regression_metrics(actual, pred)
    metrics.update(_threshold_scores(actual, pred, threshold, danger_threshold))
    artifact_dir = project / "models"
    artifact_dir.mkdir(parents=True, exist_ok=True)
    base = _slug(station) + f"_{horizon}h_lstm"
    model_path = artifact_dir / f"{base}.keras"
    metadata_path = artifact_dir / f"{base}.pkl"
    artifact = None
    if save_artifact:
        model.save(model_path)
        with metadata_path.open("wb") as handle:
            pickle.dump({"scaler": scaler, "features": feature_columns, "horizon_hours": horizon, "station": station, "model_type": "LSTM", "target_mode": "stage_delta_from_origin"}, handle)
        artifact = {"model": "LSTM", "artifact": model_path.relative_to(project).as_posix(), "metadata": metadata_path.relative_to(project).as_posix()}
    predictions = [
        {"station": station, "horizon_hours": horizon, "model": "LSTM", "target_time": pd.Timestamp(t).isoformat(), "actual_m": float(y), "predicted_m": float(p)}
        for t, y, p in zip(test_times, actual, pred)
    ]
    row = {"station": station, "horizon_hours": horizon, "model": "LSTM", "selected_by_validation": False, "validation_mae": best["validation_mae"], "train_end": str(train_cut), "validation_end": str(validation_cut), **metrics, "parameters": json.dumps({"sequence_length": 24, "target": "stage_delta_from_origin", "epochs": best["best_epoch"]}), "artifact": model_path.relative_to(project).as_posix() if save_artifact else None}
    return row, predictions, artifact or {}


def _write_plots(project: Path, metrics: pd.DataFrame, predictions: pd.DataFrame, chosen: dict[int, str]) -> list[str]:
    matplotlib_config = project / ".mplconfig"
    matplotlib_config.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(matplotlib_config))
    import matplotlib.pyplot as plt

    figure_dir = project / "reports" / "figures"
    figure_dir.mkdir(parents=True, exist_ok=True)
    created: list[str] = []
    if metrics.empty:
        return created
    fig, ax = plt.subplots(figsize=(9, 5))
    for name, group in metrics.groupby("model"):
        ax.plot(group["horizon_hours"], group["mae"], marker="o", label=name)
    ax.set(xlabel="Forecast horizon (hours)", ylabel="Test MAE (m)", title="Model test MAE by horizon")
    ax.grid(alpha=0.25); ax.legend()
    path = figure_dir / "model_test_mae_by_horizon.png"
    fig.tight_layout(); fig.savefig(path, dpi=160); plt.close(fig); created.append(path.relative_to(project).as_posix())
    for horizon, model_name in chosen.items():
        subset = predictions.loc[(predictions["horizon_hours"] == horizon) & (predictions["model"] == model_name)].copy()
        if subset.empty:
            continue
        subset["target_time"] = pd.to_datetime(subset["target_time"])
        fig, ax = plt.subplots(figsize=(12, 4.5))
        ax.plot(subset["target_time"], subset["actual_m"], label="Observed", linewidth=0.9)
        ax.plot(subset["target_time"], subset["predicted_m"], label="Predicted", linewidth=0.9, alpha=0.85)
        ax.set(xlabel="Target time", ylabel="Water level (m)", title=f"Held-out test: {horizon} h forecast · {model_name}")
        ax.grid(alpha=0.25); ax.legend()
        path = figure_dir / f"test_actual_vs_predicted_{horizon}h.png"
        fig.tight_layout(); fig.savefig(path, dpi=160); plt.close(fig); created.append(path.relative_to(project).as_posix())
        fig, ax = plt.subplots(figsize=(6.5, 4.5))
        ax.hist(subset["predicted_m"] - subset["actual_m"], bins=40, color="#2878B5", alpha=0.85)
        ax.set(xlabel="Prediction residual (m)", ylabel="Count", title=f"Test residuals · {horizon} h")
        ax.grid(axis="y", alpha=0.2)
        path = figure_dir / f"test_residuals_{horizon}h.png"
        fig.tight_layout(); fig.savefig(path, dpi=160); plt.close(fig); created.append(path.relative_to(project).as_posix())
    return created


def train(project_dir: Path) -> dict[str, object]:
    config = yaml.safe_load((project_dir / "config.yaml").read_text(encoding="utf-8"))
    station = str(config["study_station"])
    if not config.get("quality_control", {}).get("level_series_verified", False):
        status = {
            "status": "blocked_by_data_review",
            "station": station,
            "reason": "The configured station's stage series has not passed the review gate. Confirm station identity, units, gauge reference, timestamp clock, and source-value validity in config.yaml before fitting models.",
            "trained_models": [],
            "test_metrics": None,
        }
        _save_status(project_dir, status)
        return status
    input_path = project_dir / "data" / "processed" / "model_input.csv"
    if not input_path.exists():
        status = {"status": "missing_model_input", "station": station, "reason": "Create data/processed/model_input.csv using the documented import contract.", "trained_models": [], "test_metrics": None}
        _save_status(project_dir, status)
        return status

    source = pd.read_csv(input_path, parse_dates=["timestamp"])
    source = source.loc[source["station"].astype(str) == station].sort_values("timestamp")
    feature_frame = build_feature_frame(source, rainfall_column="rainfall_mm" if "rainfall_mm" in source else None)
    if feature_frame.empty:
        status = {"status": "no_features", "station": station, "reason": "No usable hourly samples were produced.", "trained_models": [], "test_metrics": None}
        _save_status(project_dir, status)
        return status
    result_dir = project_dir / "reports" / "model_results"
    model_dir = project_dir / "models"
    result_dir.mkdir(parents=True, exist_ok=True)
    model_dir.mkdir(parents=True, exist_ok=True)
    target_columns = [f"target_{h}h_m" for h in HORIZONS]
    target_time_columns = [f"target_time_{h}h" for h in HORIZONS]
    excluded = {"timestamp", *target_columns, *target_time_columns}
    features = [column for column in feature_frame.columns if column not in excluded]
    training_period = config.get("training_period", {})
    period_start = pd.Timestamp(training_period.get("start", feature_frame["timestamp"].min()))
    period_end = pd.Timestamp(training_period.get("end_exclusive", feature_frame["timestamp"].max()))
    grid = _model_grid()
    threshold_cfg = config.get("thresholds", {})
    warning_threshold = threshold_cfg.get("warning_level_m") if threshold_cfg.get("verified_for_use", False) and threshold_cfg.get("station") == station else None
    danger_threshold = threshold_cfg.get("danger_level_m") if threshold_cfg.get("verified_for_use", False) and threshold_cfg.get("station") == station else None
    metric_rows: list[dict[str, object]] = []
    grid_rows: list[dict[str, object]] = []
    prediction_rows: list[dict[str, object]] = []
    selected_models: dict[int, str] = {}
    selected_artifacts: dict[str, dict[str, str]] = {}

    for horizon in HORIZONS:
        print(f"Training {horizon}h horizon models...", flush=True)
        target_col, target_time_col = f"target_{horizon}h_m", f"target_time_{horizon}h"
        target_times = pd.to_datetime(feature_frame[target_time_col], errors="coerce")
        in_period = (target_times >= period_start) & (target_times < period_end)
        current_observed = feature_frame["level_lag_0h_m"].notna()
        sample = feature_frame.loc[
            in_period & current_observed & feature_frame[target_col].notna()
        ].copy()
        sequence_data = None
        try:
            import tensorflow  # noqa: F401

            sequence_data = _build_lstm_sequence_data(feature_frame, features, target_col, target_time_col)
            if len(sequence_data["endpoints"]):
                sequence_period = (
                    (sequence_data["target_times"] >= period_start)
                    & (sequence_data["target_times"] < period_end)
                )
                sequence_origins = sequence_data["origin_times"].loc[sequence_period]
                sample = sample.loc[sample["timestamp"].isin(sequence_origins)].copy()
        except ImportError:
            sequence_data = None
        try:
            train_mask, val_mask, test_mask, train_cut, validation_cut = chronological_masks(sample[target_time_col])
        except ValueError as error:
            grid_rows.append({"horizon_hours": horizon, "model": "all", "status": str(error)})
            continue
        fit_mask = train_mask | val_mask
        val_mask &= sample["timestamp"] > train_cut
        test_mask &= sample["timestamp"] > validation_cut
        x, y = sample[features], pd.to_numeric(sample[target_col], errors="coerce")
        val_bests: dict[str, tuple[float, object, dict[str, object]]] = {}
        for model_name, candidates in grid.items():
            for estimator, parameters in candidates:
                try:
                    estimator.fit(x.loc[train_mask], y.loc[train_mask])
                    validation_pred = estimator.predict(x.loc[val_mask])
                    val_metric = regression_metrics(y.loc[val_mask].to_numpy(), validation_pred)
                    mae = val_metric["mae"]
                    grid_rows.append({"horizon_hours": horizon, "model": model_name, "parameters": json.dumps(parameters), "validation_mae": mae, "status": "ok"})
                    if mae is not None and (model_name not in val_bests or float(mae) < val_bests[model_name][0]):
                        val_bests[model_name] = (float(mae), estimator, parameters)
                except Exception as error:
                    grid_rows.append({"horizon_hours": horizon, "model": model_name, "parameters": json.dumps(parameters), "validation_mae": None, "status": f"failed: {error.__class__.__name__}: {error}"})

        try:
            lstm_best = _lstm_validation(
                feature_frame,
                features,
                target_col,
                target_time_col,
                train_cut,
                validation_cut,
                period_start,
                period_end,
                sequence_data=sequence_data,
            )
        except Exception as error:
            lstm_best = None
            grid_rows.append({"horizon_hours": horizon, "model": "LSTM", "parameters": "sequence_length=24", "validation_mae": None, "status": f"failed: {error.__class__.__name__}: {error}"})
        if lstm_best is not None and lstm_best["validation_mae"] is not None:
            val_bests["LSTM"] = (float(lstm_best["validation_mae"]), lstm_best, {"sequence_length": 24, "epochs": lstm_best["best_epoch"]})
            grid_rows.append({"horizon_hours": horizon, "model": "LSTM", "parameters": json.dumps({"sequence_length": 24, "epochs": lstm_best["best_epoch"]}), "validation_mae": lstm_best["validation_mae"], "status": "ok"})
            print(f"  {horizon}h LSTM validation complete (best epoch {lstm_best['best_epoch']}).", flush=True)
        elif lstm_best is None:
            grid_rows.append({"horizon_hours": horizon, "model": "LSTM", "parameters": "sequence_length=24", "validation_mae": None, "status": "skipped: TensorFlow unavailable or not enough complete 24-hour windows"})

        if not val_bests:
            continue
        selected_name = min(val_bests, key=lambda name: val_bests[name][0])
        selected_models[horizon] = selected_name
        test_y = y.loc[test_mask].to_numpy()
        for model_name, (validation_mae, candidate, parameters) in val_bests.items():
            if model_name == "LSTM":
                try:
                    is_selected = model_name == selected_name
                    row, preds, artifact = _fit_lstm_final(project_dir, station, horizon, features, candidate, train_cut, validation_cut, warning_threshold, danger_threshold, save_artifact=is_selected)
                    row["selected_by_validation"] = model_name == selected_name
                    metric_rows.append(row); prediction_rows.extend(preds)
                    if is_selected:
                        selected_artifacts[f"{horizon}h:{model_name}"] = artifact
                except Exception as error:
                    grid_rows.append({"horizon_hours": horizon, "model": "LSTM", "parameters": json.dumps(parameters), "validation_mae": validation_mae, "status": f"final fit failed: {error.__class__.__name__}: {error}"})
                continue
            estimator = candidate
            try:
                estimator.fit(x.loc[fit_mask], y.loc[fit_mask])
                test_pred = estimator.predict(x.loc[test_mask])
                test_metrics = regression_metrics(test_y, test_pred)
                test_metrics.update(_threshold_scores(test_y, test_pred, warning_threshold, danger_threshold))
                is_selected = model_name == selected_name
                artifact_path = model_dir / f"{_slug(station)}_{horizon}h_{_slug(model_name)}.pkl"
                if is_selected:
                    with artifact_path.open("wb") as handle:
                        pickle.dump({"model": estimator, "features": features, "horizon_hours": horizon, "station": station, "model_type": "sklearn"}, handle)
                metric_rows.append({"station": station, "horizon_hours": horizon, "model": model_name, "selected_by_validation": is_selected, "validation_mae": validation_mae, "train_end": str(train_cut), "validation_end": str(validation_cut), **test_metrics, "parameters": json.dumps(parameters), "artifact": artifact_path.relative_to(project_dir).as_posix() if is_selected else None})
                for target_time, actual, predicted in zip(sample.loc[test_mask, target_time_col], test_y, test_pred):
                    prediction_rows.append({"station": station, "horizon_hours": horizon, "model": model_name, "target_time": pd.Timestamp(target_time).isoformat(), "actual_m": float(actual), "predicted_m": float(predicted)})
                if is_selected:
                    selected_artifacts[f"{horizon}h:{model_name}"] = {"model": model_name, "artifact": artifact_path.relative_to(project_dir).as_posix()}
                    final_estimator = estimator[-1] if hasattr(estimator, "steps") else estimator
                    importance = getattr(final_estimator, "feature_importances_", None)
                    if importance is not None:
                        importance_frame = pd.DataFrame({"feature": features, "importance": importance}).sort_values("importance", ascending=False)
                        importance_frame.to_csv(result_dir / f"feature_importance_{horizon}h.csv", index=False)
            except Exception as error:
                grid_rows.append({"horizon_hours": horizon, "model": model_name, "parameters": json.dumps(parameters), "validation_mae": validation_mae, "status": f"final fit failed: {error.__class__.__name__}: {error}"})

    metrics = pd.DataFrame(metric_rows)
    predictions = pd.DataFrame(prediction_rows)
    metrics_path = result_dir / "metrics.csv"
    grid_path = result_dir / "validation_grid.csv"
    predictions_path = result_dir / "test_predictions.csv"
    metrics.to_csv(metrics_path, index=False)
    pd.DataFrame(grid_rows).to_csv(grid_path, index=False)
    predictions.to_csv(predictions_path, index=False)
    figures = _write_plots(project_dir, metrics, predictions, selected_models)
    status = {
        "status": ("complete" if len(selected_artifacts) == len(HORIZONS) else "partial" if selected_artifacts else "no_valid_horizons"),
        "station": station,
        "trained_models": sorted(metrics["model"].dropna().unique().tolist()) if not metrics.empty else [],
        "selected_by_validation": {f"{h}h": model for h, model in selected_models.items()},
        "metrics_file": metrics_path.relative_to(project_dir).as_posix(),
        "validation_grid_file": grid_path.relative_to(project_dir).as_posix(),
        "test_predictions_file": predictions_path.relative_to(project_dir).as_posix(),
        "artifacts": selected_artifacts,
        "figures": figures,
        "split": "chronological by target timestamp: 70% train, next 15% validation, final 15% test; validation and test origins must follow the prior fit cutoff",
        "training_period": {
            "start": period_start.isoformat(),
            "end_exclusive": period_end.isoformat(),
        },
        "tuning": "small declared model grids selected by validation MAE; test set remains unseen until final evaluation",
        "sample_alignment": "Candidates within each horizon share exact forecast-origin and target samples. When the LSTM is evaluated, this set is restricted to origins with complete 24-hour feature windows.",
        "lstm_evaluation": {
            "evaluated": any(row.get("model") == "LSTM" for row in metric_rows),
            "sequence_length_hours": 24,
            "target": "stage change relative to observed origin level; restored to absolute stage for scoring and inference",
        },
        "uncertainty": "not estimated; no interval is reported",
    }
    keep_artifacts: set[str] = set()
    for artifact in selected_artifacts.values():
        keep_artifacts.update(
            Path(artifact[key]).name
            for key in ("artifact", "metadata")
            if artifact.get(key)
        )
    model_dir_resolved = model_dir.resolve()
    for artifact_path in model_dir.glob(f"{_slug(station)}_*"):
        if (
            artifact_path.is_file()
            and artifact_path.resolve().parent == model_dir_resolved
            and artifact_path.suffix in {".pkl", ".keras"}
            and artifact_path.name not in keep_artifacts
        ):
            artifact_path.unlink()
    _save_status(project_dir, status)
    return status


if __name__ == "__main__":
    project = Path(__file__).resolve().parents[1]
    print(json.dumps(train(project), indent=2))
