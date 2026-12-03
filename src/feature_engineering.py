"""Leakage-safe direct-horizon feature creation for hourly stage series."""

from __future__ import annotations

import numpy as np
import pandas as pd


LEVEL_LAGS = (0, 1, 3, 6, 12, 24)
WINDOWS = (6, 12, 24)
HORIZONS = (1, 3, 6, 12, 24)


def build_feature_frame(
    hourly: pd.DataFrame,
    level_column: str = "level_m",
    rainfall_column: str | None = None,
    horizons: tuple[int, ...] = HORIZONS,
) -> pd.DataFrame:
    """Build origin-time features and exact future targets.

    No future rainfall is used. Optional rainfall features use only prior
    hourly observations and remain NaN when rainfall is unobserved.
    """
    if not {"timestamp", level_column}.issubset(hourly.columns):
        raise ValueError(f"hourly input must contain timestamp and {level_column}")
    frame = hourly[["timestamp", level_column] + ([rainfall_column] if rainfall_column and rainfall_column in hourly else [])].copy()
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="coerce")
    frame[level_column] = pd.to_numeric(frame[level_column], errors="coerce")
    frame = frame.dropna(subset=["timestamp"]).sort_values("timestamp").drop_duplicates("timestamp", keep="last")
    frame = frame.set_index("timestamp")
    if frame.empty:
        return pd.DataFrame()
    index = pd.date_range(frame.index.min().floor("h"), frame.index.max().floor("h"), freq="h")
    frame = frame.reindex(index)
    frame.index.name = "timestamp"
    level = frame[level_column]
    features = pd.DataFrame(index=frame.index)
    for lag in LEVEL_LAGS:
        features[f"level_lag_{lag}h_m"] = level.shift(lag)
    for window in WINDOWS:
        features[f"level_mean_{window}h_m"] = level.rolling(window, min_periods=window).mean()
        features[f"level_std_{window}h_m"] = level.rolling(window, min_periods=window).std()
        features[f"level_min_{window}h_m"] = level.rolling(window, min_periods=window).min()
        features[f"level_max_{window}h_m"] = level.rolling(window, min_periods=window).max()
    features["level_change_1h_m"] = level.diff(1)
    features["level_change_6h_m"] = level.diff(6)
    if rainfall_column and rainfall_column in frame:
        rain = pd.to_numeric(frame[rainfall_column], errors="coerce")
        past_rain = rain.shift(1)
        for lag in (1, 3, 6, 12, 24):
            features[f"rain_lag_{lag}h_mm"] = rain.shift(lag)
        for window in WINDOWS:
            features[f"rain_sum_{window}h_mm"] = past_rain.rolling(window, min_periods=window).sum()
            features[f"rain_max_{window}h_mm"] = past_rain.rolling(window, min_periods=window).max()
    hour = features.index.hour
    month = features.index.month
    features["hour"] = hour
    features["day_of_year"] = features.index.dayofyear
    features["month"] = month
    features["is_monsoon_jun_sep"] = month.isin((6, 7, 8, 9)).astype(int)
    features["hour_sin"] = np.sin(2 * np.pi * hour / 24)
    features["hour_cos"] = np.cos(2 * np.pi * hour / 24)
    features["month_sin"] = np.sin(2 * np.pi * month / 12)
    features["month_cos"] = np.cos(2 * np.pi * month / 12)
    result = features.copy()
    result["timestamp"] = result.index
    for horizon in horizons:
        target_times = result.index + pd.Timedelta(horizon, unit="h")
        result[f"target_{horizon}h_m"] = pd.Series(level.reindex(target_times).to_numpy(), index=result.index)
        result[f"target_time_{horizon}h"] = target_times
    return result.reset_index(drop=True)
