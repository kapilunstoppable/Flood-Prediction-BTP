"""Optional Keras LSTM sequence model. TensorFlow is an optional dependency."""

from __future__ import annotations

from typing import Any

import numpy as np


def stage_delta_targets(target_levels: np.ndarray, origin_levels: np.ndarray) -> np.ndarray:
    """Express future stage as a change from the observed stage at origin."""
    return np.asarray(target_levels, dtype=np.float32) - np.asarray(origin_levels, dtype=np.float32)


def restore_stage_levels(stage_deltas: np.ndarray, origin_levels: np.ndarray) -> np.ndarray:
    """Convert predicted stage changes back to absolute gauge levels."""
    return np.asarray(stage_deltas, dtype=np.float32) + np.asarray(origin_levels, dtype=np.float32)


def build_lstm(input_shape: tuple[int, int], horizon: int = 1) -> Any:
    try:
        from tensorflow import keras
    except ImportError as exc:
        raise RuntimeError("Install the optional tensorflow dependency to use the LSTM model.") from exc
    model = keras.Sequential(
        [
            keras.layers.Input(shape=input_shape),
            keras.layers.LSTM(16),
            keras.layers.Dropout(0.1),
            keras.layers.Dense(8, activation="relu"),
            keras.layers.Dense(1),
        ]
    )
    model.compile(optimizer=keras.optimizers.Adam(learning_rate=1e-3), loss="mae", metrics=["mse"])
    model.horizon_hours = horizon
    return model


def make_sequences(values: np.ndarray, targets: np.ndarray, sequence_length: int = 24) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Create aligned windows; return endpoint indices to preserve time splits."""
    x = np.asarray(values, dtype=np.float32)
    y = np.asarray(targets, dtype=np.float32)
    xs, ys, endpoints = [], [], []
    for end in range(sequence_length - 1, len(x)):
        window = x[end - sequence_length + 1 : end + 1]
        if np.isfinite(window).all() and np.isfinite(y[end]):
            xs.append(window)
            ys.append(y[end])
            endpoints.append(end)
    return np.asarray(xs), np.asarray(ys), np.asarray(endpoints, dtype=int)
