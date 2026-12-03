"""Chronological splits and regression metrics for direct forecasts."""

from __future__ import annotations

import numpy as np
import pandas as pd


class PersistenceRegressor:
    """Naive benchmark: carry the latest observed level forward."""

    def fit(self, x: pd.DataFrame, y: pd.Series) -> "PersistenceRegressor":
        if "level_lag_0h_m" not in x.columns:
            raise ValueError("Persistence benchmark requires level_lag_0h_m")
        return self

    def predict(self, x: pd.DataFrame) -> np.ndarray:
        if "level_lag_0h_m" not in x.columns:
            raise ValueError("Persistence benchmark requires level_lag_0h_m")
        return pd.to_numeric(x["level_lag_0h_m"], errors="coerce").to_numpy(dtype=float)


def chronological_masks(sample_times: pd.Series) -> tuple[pd.Series, pd.Series, pd.Series, pd.Timestamp, pd.Timestamp]:
    """Return 70/15/15 chronological masks using unique sample-time cutoffs."""
    times = pd.to_datetime(sample_times)
    unique = pd.Index(times.dropna().sort_values().unique())
    if len(unique) < 20:
        raise ValueError("At least 20 unique target timestamps are required for chronological evaluation.")
    train_cut = unique[int(len(unique) * 0.70)]
    validation_cut = unique[int(len(unique) * 0.85)]
    train = times <= train_cut
    validation = (times > train_cut) & (times <= validation_cut)
    test = times > validation_cut
    return train, validation, test, pd.Timestamp(train_cut), pd.Timestamp(validation_cut)


def regression_metrics(actual: np.ndarray, predicted: np.ndarray) -> dict[str, float | None]:
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    valid = np.isfinite(actual) & np.isfinite(predicted)
    actual, predicted = actual[valid], predicted[valid]
    if not len(actual):
        return {"n": 0, "mae": None, "rmse": None, "r2": None}
    error = predicted - actual
    denominator = np.sum((actual - actual.mean()) ** 2)
    r2 = 1 - float(np.sum(error**2) / denominator) if denominator > 0 else None
    return {
        "n": int(len(actual)),
        "mae": float(np.mean(np.abs(error))),
        "rmse": float(np.sqrt(np.mean(error**2))),
        "r2": r2,
    }


def threshold_event_metrics(
    actual: np.ndarray,
    predicted: np.ndarray,
    threshold_m: float,
    prefix: str = "warning",
) -> dict[str, int | float | None]:
    """Score threshold exceedance detection; this is not a flood probability."""
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    valid = np.isfinite(actual) & np.isfinite(predicted)
    actual_event = actual[valid] >= float(threshold_m)
    predicted_event = predicted[valid] >= float(threshold_m)
    tp = int(np.sum(actual_event & predicted_event))
    fp = int(np.sum(~actual_event & predicted_event))
    fn = int(np.sum(actual_event & ~predicted_event))
    tn = int(np.sum(~actual_event & ~predicted_event))
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    denominator = 2 * tp + fp + fn
    f1 = 2 * tp / denominator if denominator else None
    return {
        f"{prefix}_threshold_m": float(threshold_m),
        f"{prefix}_tp": tp,
        f"{prefix}_fp": fp,
        f"{prefix}_fn": fn,
        f"{prefix}_tn": tn,
        f"{prefix}_precision": precision,
        f"{prefix}_recall": recall,
        f"{prefix}_f1": f1,
        f"{prefix}_actual_exceedance_n": int(actual_event.sum()),
        f"{prefix}_predicted_exceedance_n": int(predicted_event.sum()),
    }
