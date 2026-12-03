"""Create exploratory plots from downloaded observations without imputing gaps."""

from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

from .data_discovery import parse_source_time


def monthly_rainfall_summary(rain: pd.DataFrame) -> pd.DataFrame:
    """Summarize recorded monthly rainfall without turning all-missing groups into zero."""
    value_column = "Telemetry Hourly Rainfall (mm)"
    frame = rain[["Station", "timestamp", value_column]].copy()
    frame[value_column] = pd.to_numeric(frame[value_column], errors="coerce")
    frame["month"] = pd.to_datetime(frame["timestamp"], errors="coerce").dt.month
    return (
        frame.groupby(["Station", "month"], as_index=False)[value_column]
        .agg(recorded_sum=lambda values: values.sum(min_count=1), valid_count="count")
    )


def rainfall_stage_lag_correlations(
    stage: pd.DataFrame,
    rainfall: pd.DataFrame,
    lags: range = range(1, 25),
    min_pairs: int = 30,
) -> pd.DataFrame:
    """Explore rainfall at t versus exact observed stage change at t+lag.

    This is descriptive only. Rainfall and stage timestamps are matched exactly,
    missing hours remain missing, and no interpolated pairs are manufactured.
    """
    columns = ["lag_hours", "pair_count", "pearson_r"]
    if not {"timestamp", "level_m"}.issubset(stage) or not {"timestamp", "rainfall_mm"}.issubset(rainfall):
        raise ValueError("stage and rainfall need timestamp/value columns")
    levels = stage[["timestamp", "level_m"]].copy()
    levels["timestamp"] = pd.to_datetime(levels["timestamp"], errors="coerce")
    levels["level_m"] = pd.to_numeric(levels["level_m"], errors="coerce")
    levels = levels.dropna().drop_duplicates("timestamp", keep="last").set_index("timestamp")["level_m"].sort_index()
    rain = rainfall[["timestamp", "rainfall_mm"]].copy()
    rain["timestamp"] = pd.to_datetime(rain["timestamp"], errors="coerce")
    rain["rainfall_mm"] = pd.to_numeric(rain["rainfall_mm"], errors="coerce")
    rain = rain.dropna().drop_duplicates("timestamp", keep="last").set_index("timestamp")["rainfall_mm"].sort_index()
    rows: list[dict[str, object]] = []
    for lag in lags:
        start = levels.reindex(rain.index)
        future = levels.reindex(rain.index + pd.to_timedelta(int(lag), unit="h")).to_numpy()
        pairs = pd.DataFrame({"rainfall_mm": rain.to_numpy(), "stage_change_m": future - start.to_numpy()}).dropna()
        if len(pairs) >= min_pairs and pairs["rainfall_mm"].nunique() > 1 and pairs["stage_change_m"].nunique() > 1:
            correlation = float(pairs["rainfall_mm"].corr(pairs["stage_change_m"]))
        else:
            correlation = np.nan
        rows.append({"lag_hours": int(lag), "pair_count": len(pairs), "pearson_r": correlation})
    return pd.DataFrame(rows, columns=columns)


def stage_eda_summary(stage: pd.DataFrame, modeling_start: str = "2021-01-01", modeling_end: str = "2026-01-01") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return overall/seasonal stage summaries and annual modeling-window coverage."""
    frame = stage[["timestamp", "level_m"]].copy()
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="coerce")
    frame["level_m"] = pd.to_numeric(frame["level_m"], errors="coerce")
    frame = frame.dropna().drop_duplicates("timestamp", keep="last").sort_values("timestamp")
    if frame.empty:
        return pd.DataFrame(), pd.DataFrame()
    frame["period"] = np.where(frame.timestamp.dt.month.between(6, 9), "Monsoon (Jun-Sep)", "Non-monsoon")
    one_hour_pairs = frame.timestamp.diff().eq(pd.to_timedelta(1, unit="h"))
    one_hour_change = frame.level_m.diff().loc[one_hour_pairs].dropna()
    rows: list[dict[str, object]] = []
    rows.append({
        "period": "All available observations",
        "observed_hours": len(frame),
        "median_m": frame.level_m.median(),
        "p90_m": frame.level_m.quantile(0.9),
        "maximum_m": frame.level_m.max(),
        "maximum_time": frame.loc[frame.level_m.idxmax(), "timestamp"].isoformat(),
        "exact_one_hour_pairs": len(one_hour_change),
        "largest_one_hour_rise_m": one_hour_change.max() if not one_hour_change.empty else np.nan,
        "largest_one_hour_fall_m": one_hour_change.min() if not one_hour_change.empty else np.nan,
    })
    for period, group in frame.groupby("period", sort=False):
        rows.append({
            "period": period,
            "observed_hours": len(group),
            "median_m": group.level_m.median(),
            "p90_m": group.level_m.quantile(0.9),
            "maximum_m": group.level_m.max(),
            "maximum_time": group.loc[group.level_m.idxmax(), "timestamp"].isoformat(),
        })
    start, end = pd.Timestamp(modeling_start), pd.Timestamp(modeling_end)
    window = frame.loc[(frame.timestamp >= start) & (frame.timestamp < end)].copy()
    expected = pd.date_range(start, end, freq="h", inclusive="left")
    counts = window.assign(year=window.timestamp.dt.year).groupby("year").size()
    annual = pd.DataFrame({"year": range(start.year, end.year), "observed_hours": [int(counts.get(year, 0)) for year in range(start.year, end.year)]})
    annual["possible_hours"] = [len(expected[expected.year == year]) for year in annual.year]
    annual["coverage_pct"] = 100 * annual.observed_hours / annual.possible_hours
    return pd.DataFrame(rows), annual


def create_figures(project: Path) -> list[Path]:
    matplotlib_config = project / ".mplconfig"
    matplotlib_config.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(matplotlib_config))
    import matplotlib.pyplot as plt

    raw = project / "data" / "raw"
    out = project / "reports" / "figures"
    out.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []
    selected_stage_path = project / "data" / "processed" / "cwc_ffs_neamatighat_stage_hourly.csv"
    threshold_path = project / "data" / "metadata" / "station_thresholds.json"
    threshold_data = json.loads(threshold_path.read_text(encoding="utf-8")) if threshold_path.exists() else {}
    station_thresholds = threshold_data.get("stations", {}).get("Neamatighat", {})
    if selected_stage_path.exists():
        stage = pd.read_csv(selected_stage_path, parse_dates=["timestamp"])
        stage["level_m"] = pd.to_numeric(stage["level_m"], errors="coerce")
        stage = stage.dropna(subset=["timestamp", "level_m"]).sort_values("timestamp")
        summary, annual_coverage = stage_eda_summary(stage)
        if not summary.empty:
            summary.to_csv(project / "reports" / "stage_eda_summary.csv", index=False)
        if not annual_coverage.empty:
            annual_coverage.to_csv(project / "reports" / "stage_annual_coverage.csv", index=False)

        daily = stage.set_index("timestamp")["level_m"].resample("D").agg(["median", "max"]).dropna(how="all")
        fig, ax = plt.subplots(figsize=(14, 5))
        ax.plot(daily.index, daily["median"], color="#246B8E", linewidth=0.7, label="Daily median")
        ax.plot(daily.index, daily["max"], color="#E08A35", linewidth=0.55, alpha=0.7, label="Daily maximum")
        for key, color in (("warning", "#D99B00"), ("danger", "#D64045"), ("hfl", "#6B3E8E")):
            value = station_thresholds.get(key)
            if value is not None:
                ax.axhline(float(value), color=color, linestyle="--" if key != "hfl" else ":", label=f"CWC {key}: {value:.2f} m")
        ax.set(title="Neamatighat observed stage · daily summaries", xlabel="CWC source clock", ylabel="Water level (m)")
        ax.grid(alpha=0.2); ax.legend(ncol=2)
        fig.tight_layout()
        path = out / "neamatighat_stage_daily_history.png"
        fig.savefig(path, dpi=160); plt.close(fig); created.append(path)

        stage["month"] = stage.timestamp.dt.month
        monthly = stage.groupby("month").level_m.agg(median="median", p90=lambda values: values.quantile(0.9)).reindex(range(1, 13))
        fig, ax = plt.subplots(figsize=(10, 4.5))
        ax.plot(monthly.index, monthly["median"], marker="o", label="Median")
        ax.plot(monthly.index, monthly["p90"], marker="o", label="90th percentile")
        ax.set(xticks=range(1, 13), xlabel="Calendar month", ylabel="Water level (m)", title="Neamatighat seasonal stage profile")
        ax.grid(alpha=0.25); ax.legend()
        fig.tight_layout()
        path = out / "neamatighat_monthly_stage_profile.png"
        fig.savefig(path, dpi=160); plt.close(fig); created.append(path)

        stage["season"] = np.where(stage.timestamp.dt.month.between(6, 9), "Monsoon (Jun-Sep)", "Non-monsoon")
        season_values = [stage.loc[stage.season == name, "level_m"].to_numpy() for name in ("Non-monsoon", "Monsoon (Jun-Sep)")]
        fig, ax = plt.subplots(figsize=(8, 4.5))
        try:
            ax.boxplot(season_values, tick_labels=("Non-monsoon", "Monsoon (Jun-Sep)"), showfliers=False)
        except TypeError:  # Matplotlib < 3.9 calls these labels.
            ax.boxplot(season_values, labels=("Non-monsoon", "Monsoon (Jun-Sep)"), showfliers=False)
        ax.set(ylabel="Observed water level (m)", title="Observed Neamatighat stage by season")
        ax.grid(axis="y", alpha=0.25)
        fig.tight_layout()
        path = out / "neamatighat_monsoon_stage_comparison.png"
        fig.savefig(path, dpi=160); plt.close(fig); created.append(path)

        hourly_gap = stage.timestamp.diff().eq(pd.to_timedelta(1, unit="h"))
        rise_fall = stage.level_m.diff().loc[hourly_gap].dropna()
        fig, ax = plt.subplots(figsize=(9, 4.5))
        if not rise_fall.empty:
            ax.hist(rise_fall, bins=50, color="#2878B5", alpha=0.85)
            ax.axvline(0, color="#444444", linewidth=1)
            ax.set_xlabel("One-hour stage change (m)")
            ax.set_ylabel("Count")
            ax.set_title(f"Neamatighat one-hour rise/fall · {len(rise_fall):,} exact consecutive pairs")
        else:
            ax.text(0.5, 0.5, "No exact consecutive hourly pairs available", transform=ax.transAxes, ha="center")
            ax.set_axis_off()
        fig.tight_layout()
        path = out / "neamatighat_hourly_rise_fall.png"
        fig.savefig(path, dpi=160); plt.close(fig); created.append(path)

        modeling_start, modeling_end = pd.Timestamp("2021-01-01"), pd.Timestamp("2026-01-01")
        model_stage = stage.loc[(stage.timestamp >= modeling_start) & (stage.timestamp < modeling_end)].copy()
        model_stage["year"] = model_stage.timestamp.dt.year
        observed_counts = model_stage.groupby("year").size()
        years = list(range(2021, 2026))
        possible = [len(pd.date_range(f"{year}-01-01", f"{year + 1}-01-01", freq="h", inclusive="left")) for year in years]
        coverage = [100 * int(observed_counts.get(year, 0)) / possible[index] for index, year in enumerate(years)]
        fig, ax = plt.subplots(figsize=(9, 4.5))
        bars = ax.bar(years, coverage, color="#2878B5")
        ax.bar_label(bars, fmt="%.1f%%")
        ax.set(xticks=years, ylim=(0, 100), xlabel="Year", ylabel="Observed hourly bins (%)", title="Neamatighat telemetry coverage during model period")
        ax.grid(axis="y", alpha=0.2)
        fig.tight_layout()
        path = out / "neamatighat_annual_hourly_coverage.png"
        fig.savefig(path, dpi=160); plt.close(fig); created.append(path)

        daily_peaks = daily["max"].dropna().nlargest(10).sort_values()
        fig, ax = plt.subplots(figsize=(10, 5))
        ax.barh(daily_peaks.index.strftime("%Y-%m-%d"), daily_peaks.values, color="#D76F42")
        ax.set(xlabel="Daily maximum stage (m)", title="Ten highest observed Neamatighat daily maxima")
        ax.grid(axis="x", alpha=0.2)
        fig.tight_layout()
        path = out / "neamatighat_top_daily_peaks.png"
        fig.savefig(path, dpi=160); plt.close(fig); created.append(path)

    level_path = raw / "assam_river_level_2021_2025.csv"
    if level_path.exists():
        level = pd.read_csv(level_path, low_memory=False)
        level["timestamp"] = parse_source_time(level["Data Acquisition Time"])
        value_col = "River Water Level Telemetry Hourly (meter)"
        fig, axes = plt.subplots(len(level["Station"].unique()), 1, figsize=(14, 10), sharex=False)
        axes = [axes] if len(level["Station"].unique()) == 1 else list(axes)
        for axis, (name, group) in zip(axes, level.groupby("Station")):
            group = group.sort_values("timestamp")
            axis.plot(group["timestamp"], group[value_col], linewidth=0.6, alpha=0.75)
            axis.set_title(f"{name} — source-reported stage (m; unverified datum/unit)")
            axis.set_ylabel("m (as supplied)")
            axis.grid(alpha=0.2)
        fig.suptitle("Assam WRD telemetry stage: raw values shown, no outlier removal")
        fig.tight_layout()
        path = out / "available_assam_stage_raw.png"
        fig.savefig(path, dpi=160, bbox_inches="tight")
        plt.close(fig)
        created.append(path)

        fig, axes = plt.subplots(1, len(level["Station"].unique()), figsize=(15, 4))
        axes = [axes] if len(level["Station"].unique()) == 1 else list(axes)
        for axis, (name, group) in zip(axes, level.groupby("Station")):
            group = group.sort_values("timestamp")
            axis.hist(pd.to_numeric(group[value_col], errors="coerce").dropna(), bins=45, color="#2878B5", alpha=0.85)
            axis.set_title(name)
            axis.set_xlabel("Source-reported stage (m)")
            axis.grid(axis="y", alpha=0.2)
        fig.suptitle("Stage value distributions — review extreme values before modeling")
        fig.tight_layout()
        path = out / "available_assam_stage_distributions.png"
        fig.savefig(path, dpi=160, bbox_inches="tight")
        plt.close(fig)
        created.append(path)

    rain_path = raw / "cwc_assam_rainfall_2021_2025.csv"
    if rain_path.exists():
        rain = pd.read_csv(rain_path, low_memory=False)
        rain["timestamp"] = parse_source_time(rain["Data Acquisition Time"])
        names = [name for name in ("Nematighat", "Goalpara", "Tezpur", "Guwahati(D.C.Court)", "Dibrugarh", "Dhubri") if name in set(rain["Station"])]
        value_column = "Telemetry Hourly Rainfall (mm)"
        rain[value_column] = pd.to_numeric(rain[value_column], errors="coerce")
        if selected_stage_path.exists() and "Nematighat" in names:
            colocated_rain = rain.loc[rain["Station"] == "Nematighat", ["timestamp", value_column]].rename(columns={value_column: "rainfall_mm"})
            stage_for_correlation = pd.read_csv(selected_stage_path, parse_dates=["timestamp"])[["timestamp", "level_m"]]
            correlations = rainfall_stage_lag_correlations(stage_for_correlation, colocated_rain)
            correlations.to_csv(project / "reports" / "rainfall_stage_lag_correlations.csv", index=False)
            fig, ax = plt.subplots(figsize=(10, 4.5))
            valid_correlations = correlations.dropna(subset=["pearson_r"])
            if valid_correlations.empty:
                ax.text(
                    0.5,
                    0.5,
                    f"Lag correlation not estimable: {int(colocated_rain.rainfall_mm.notna().sum())} numeric rainfall values at co-located Nematighat",
                    transform=ax.transAxes,
                    ha="center",
                    va="center",
                )
                ax.set_axis_off()
            else:
                ax.bar(valid_correlations.lag_hours, valid_correlations.pearson_r, color="#2878B5")
                ax.axhline(0, color="#444444", linewidth=0.8)
                ax.set(xlabel="Lag from rainfall sample to stage change (hours)", ylabel="Pearson correlation", title="Exploratory rainfall-stage lag correlation")
                ax.grid(axis="y", alpha=0.2)
            fig.tight_layout()
            path = out / "neamatighat_rainfall_stage_lag_correlation.png"
            fig.savefig(path, dpi=160); plt.close(fig); created.append(path)
        candidates = rain.loc[rain["Station"].isin(names)]
        valid_total = int(candidates[value_column].notna().sum())
        if valid_total == 0:
            for filename, title, note in (
                (
                    "cwc_candidate_rainfall_samples.png",
                    "CWC candidate rainfall data check",
                    f"{len(names)} candidate gauges · {len(candidates):,} source rows · 0 numeric rainfall values",
                ),
                (
                    "cwc_candidate_monthly_rainfall_recorded_sum.png",
                    "Monthly rainfall totals not estimable",
                    "All candidate values are missing; no zero rainfall values were substituted.",
                ),
            ):
                fig, ax = plt.subplots(figsize=(11, 3))
                ax.axis("off")
                ax.set_title(title)
                ax.text(0.5, 0.5, note, transform=ax.transAxes, ha="center", va="center", fontsize=13)
                fig.tight_layout()
                path = out / filename
                fig.savefig(path, dpi=160, bbox_inches="tight")
                plt.close(fig)
                created.append(path)
        else:
            fig, axes = plt.subplots(len(names), 1, figsize=(14, max(3, 2.3 * len(names))), sharex=True)
            axes = [axes] if len(names) == 1 else list(axes)
            for axis, name in zip(axes, names):
                group = rain.loc[rain["Station"] == name].sort_values("timestamp")
                axis.scatter(group["timestamp"], group[value_column], s=3, alpha=0.35)
                axis.set_ylabel("mm")
                axis.set_title(f"CWC rainfall telemetry: {name} (reported samples only)")
                axis.grid(alpha=0.2)
            fig.tight_layout()
            path = out / "cwc_candidate_rainfall_samples.png"
            fig.savefig(path, dpi=160, bbox_inches="tight")
            plt.close(fig)
            created.append(path)

            monthly = monthly_rainfall_summary(rain)
            subset = monthly.loc[monthly["Station"].isin(names)]
            fig, ax = plt.subplots(figsize=(12, 5))
            for name in names:
                group = subset.loc[subset["Station"] == name]
                ax.plot(group["month"], group["recorded_sum"], marker="o", label=name)
            ax.set_xticks(range(1, 13))
            ax.set_xlabel("Month")
            ax.set_ylabel("Sum of recorded sample values (mm; not gap-adjusted)")
            ax.set_title("Preliminary CWC rainfall seasonality — sparse periods are not zero-filled")
            ax.grid(alpha=0.25)
            ax.legend(ncol=2, fontsize=8)
            fig.tight_layout()
            path = out / "cwc_candidate_monthly_rainfall_recorded_sum.png"
            fig.savefig(path, dpi=160, bbox_inches="tight")
            plt.close(fig)
            created.append(path)
    return created


if __name__ == "__main__":
    project = Path(__file__).resolve().parents[1]
    for path in create_figures(project):
        print(path.relative_to(project))
