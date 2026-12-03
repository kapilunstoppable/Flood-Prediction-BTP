"""Load a saved direct-horizon model and make a forecast from observed inputs."""

from __future__ import annotations

import pickle
from pathlib import Path

import numpy as np
import pandas as pd

from .model_evaluation import PersistenceRegressor

from .feature_engineering import build_feature_frame
from .lstm_model import restore_stage_levels


class IncompleteHistory(ValueError):
    """A forecast input window is missing required gauge readings."""


def latest_lstm_window(
    frame: pd.DataFrame, feature_columns: list[str]
) -> tuple[pd.Series, pd.DataFrame]:
    """Return a complete 24-row window only when it ends at the latest observation."""
    observed = frame.loc[frame["level_lag_0h_m"].notna()]
    if observed.empty:
        raise ValueError("There is no current stage observation for an LSTM forecast.")
    usable = frame.dropna(subset=feature_columns)
    if usable.empty:
        raise IncompleteHistory("There are not enough complete observations for an LSTM forecast.")
    latest_observed = observed.iloc[-1]
    latest = usable.iloc[-1]
    if pd.Timestamp(latest["timestamp"]) != pd.Timestamp(latest_observed["timestamp"]):
        raise IncompleteHistory(
            "The latest complete LSTM feature window is older than the latest stage observation; "
            "no stale forecast was produced."
        )
    end_index = int(latest.name)
    sequence = frame.loc[max(0, end_index - 23) : end_index, feature_columns]
    if len(sequence) != 24 or not np.isfinite(sequence.to_numpy()).all():
        raise IncompleteHistory("The LSTM requires 24 consecutive complete feature rows.")
    return latest, sequence


def forecast_latest(model_path: Path, input_path: Path) -> dict[str, object]:
    if model_path.suffix == ".keras":
        metadata_path = model_path.with_suffix(".pkl")
        with metadata_path.open("rb") as handle:
            artifact = pickle.load(handle)
        model = None
    else:
        with model_path.open("rb") as handle:
            artifact = pickle.load(handle)
        model = artifact["model"]
    source = pd.read_csv(input_path, parse_dates=["timestamp"])
    source = source.loc[source["station"].astype(str) == artifact["station"]].sort_values("timestamp")
    if source.empty:
        raise ValueError(f"No input observations found for {artifact['station']}")
    observations = source.dropna(subset=["level_m", "timestamp"])
    if observations.empty:
        raise ValueError("There is no observed water level for this gauge.")
    end_time = observations["timestamp"].max()
    # The longest input needs 24 feature rows, each reaching back at most 24 hours.
    source = source.loc[source["timestamp"].between(end_time - pd.Timedelta(hours=48), end_time)]
    frame = build_feature_frame(source, rainfall_column="rainfall_mm" if "rainfall_mm" in source else None)
    feature_cols = artifact["features"]
    if artifact.get("model_type") == "LSTM":
        latest, sequence_frame = latest_lstm_window(frame, feature_cols)
        import tensorflow as tf

        model = tf.keras.models.load_model(model_path)
        sequence = sequence_frame.to_numpy(dtype=float)
        sequence = artifact["scaler"].transform(sequence).reshape(1, 24, len(feature_cols))
        prediction = float(model.predict(sequence, verbose=0).reshape(-1)[0])
        if artifact.get("target_mode") == "stage_delta_from_origin":
            prediction = float(restore_stage_levels(prediction, float(latest["level_lag_0h_m"])))
    else:
        current = frame.loc[frame["level_lag_0h_m"].notna()]
        if current.empty:
            raise ValueError("There is no current Neamatighat stage observation for a forecast.")
        latest = current.iloc[-1]
        inputs = current.loc[[current.index[-1]], feature_cols]
        if not isinstance(model, PersistenceRegressor) and not np.isfinite(inputs.to_numpy()).all():
            raise IncompleteHistory("Recent gauge readings are incomplete for this model. Refresh observations before forecasting.")
        prediction = float(model.predict(inputs)[0])
    if not np.isfinite(prediction):
        raise ValueError("The model returned a non-finite water level.")
    horizon = int(artifact["horizon_hours"])
    return {
        "station": artifact["station"],
        "origin_time": pd.Timestamp(latest["timestamp"]).isoformat(),
        "forecast_time": (pd.Timestamp(latest["timestamp"]) + pd.Timedelta(horizon, unit="h")).isoformat(),
        "horizon_hours": horizon,
        "predicted_level_m": prediction,
        "uncertainty": None,
        "uncertainty_note": "No prediction interval is available for this saved model.",
    }
