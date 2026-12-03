"""Threshold comparison only; this module does not declare a flood event."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from math import isfinite
from typing import Iterable


@dataclass(frozen=True)
class Thresholds:
    warning_m: float | None
    danger_m: float | None
    watch_m: float | None = None
    source: str | None = None
    verified_for_station: bool = False


def _valid_thresholds(thresholds: Thresholds) -> bool:
    return (
        thresholds.verified_for_station
        and all(value is not None and isfinite(value) for value in (thresholds.warning_m, thresholds.danger_m))
        and thresholds.warning_m < thresholds.danger_m
    )


def classify_level(level_m: float | None, thresholds: Thresholds) -> dict[str, object]:
    if level_m is None or not isfinite(level_m) or not _valid_thresholds(thresholds):
        return {"category": "UNCONFIGURED", "level_m": level_m, "difference_to_warning_m": None, "difference_to_danger_m": None, "source": thresholds.source}
    level = float(level_m)
    if level >= thresholds.danger_m:
        category = "DANGER"
    elif level >= thresholds.warning_m:
        category = "WARNING"
    elif thresholds.watch_m is not None and level >= thresholds.watch_m:
        category = "WATCH"
    else:
        category = "NORMAL"
    return {
        "category": category,
        "level_m": level,
        "difference_to_warning_m": round(thresholds.warning_m - level, 3),
        "difference_to_danger_m": round(thresholds.danger_m - level, 3),
        "source": thresholds.source,
    }


def first_threshold_crossing(
    forecasts: Iterable[tuple[datetime, float]],
    thresholds: Thresholds,
    threshold: str = "danger",
) -> datetime | None:
    if threshold not in {"warning", "danger"}:
        raise ValueError("threshold must be 'warning' or 'danger'")
    threshold_level = getattr(thresholds, f"{threshold}_m")
    if not _valid_thresholds(thresholds):
        return None
    ordered = sorted(forecasts, key=lambda item: item[0])
    for timestamp, forecast_level in ordered:
        if forecast_level is not None and isfinite(forecast_level) and forecast_level >= threshold_level:
            return timestamp
    return None
