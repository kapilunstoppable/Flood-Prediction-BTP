"""RiverGuard AI Streamlit dashboard."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
import yaml

from src.flood_risk import Thresholds, classify_level, first_threshold_crossing
from src.forecasting import IncompleteHistory, forecast_latest
from src.eda import monthly_rainfall_summary, rainfall_stage_lag_correlations


PROJECT = Path(__file__).resolve().parents[1]
RAW = PROJECT / "data" / "raw"
PROCESSED = PROJECT / "data" / "processed"


@st.cache_data(show_spinner=False)
def _read_csv_cached(path: str, modified_time: float, parse_dates: tuple[str, ...] = ()) -> pd.DataFrame:
    del modified_time  # The value participates in Streamlit's cache key.
    return pd.read_csv(path, parse_dates=list(parse_dates) or None)


def _latest_hourly_change(stage: pd.DataFrame) -> float | None:
    if len(stage) < 2:
        return None
    current, previous = stage.iloc[-1], stage.iloc[-2]
    if pd.Timestamp(current["timestamp"]) - pd.Timestamp(previous["timestamp"]) != pd.to_timedelta(1, unit="h"):
        return None
    return float(current["level_m"] - previous["level_m"])

st.set_page_config(page_title="RiverGuard AI | Assam", page_icon="🌊", layout="wide")
st.markdown(
    """
    <style>
    .block-container {padding-top: 1.4rem; padding-bottom: 2rem;}
    [data-testid="stMetric"] {background: #f2f7f8; border: 1px solid #dbe8ea; padding: 0.8rem; border-radius: 0.6rem;}
    .rg-note {background: #fff7e6; border-left: 4px solid #dd9b19; padding: 0.8rem 1rem; border-radius: 0.25rem;}
    </style>
    """,
    unsafe_allow_html=True,
)
st.title("🌊 RiverGuard AI")
st.caption("Assam flood forecasting and early warning research dashboard")

config = yaml.safe_load((PROJECT / "config.yaml").read_text(encoding="utf-8"))
thresholds = json.loads((PROJECT / "data" / "metadata" / "station_thresholds.json").read_text(encoding="utf-8"))
ffs_metadata_path = PROJECT / "data" / "metadata" / "cwc_ffs_neamatighat_metadata.json"
ffs_metadata = json.loads(ffs_metadata_path.read_text(encoding="utf-8")) if ffs_metadata_path.exists() else {}
status_path = PROJECT / "reports" / "model_results" / "training_status.json"
training_status = json.loads(status_path.read_text(encoding="utf-8")) if status_path.exists() else {"status": "not_run", "trained_models": []}
model_input_path = PROCESSED / "model_input.csv"
stage_data = pd.DataFrame()
latest_observation = None
if model_input_path.exists():
    stage_data = _read_csv_cached(
        str(model_input_path), model_input_path.stat().st_mtime, ("timestamp",)
    )
    stage_data = stage_data.loc[stage_data["station"].astype(str) == config["study_station"]].dropna(subset=["level_m"])
    stage_data = stage_data.sort_values("timestamp")
    if not stage_data.empty:
        latest_observation = stage_data.iloc[-1]
selected_thresholds = thresholds["stations"].get(config["study_station"], {})
threshold_config = Thresholds(
    warning_m=config.get("thresholds", {}).get("warning_level_m"),
    danger_m=config.get("thresholds", {}).get("danger_level_m"),
    source=config.get("thresholds", {}).get("source"),
    verified_for_station=(bool(config["thresholds"].get("verified_for_use"))
                          and config["thresholds"].get("station") == config["study_station"]
                          and selected_thresholds.get("warning") == config["thresholds"].get("warning_level_m")
                          and selected_thresholds.get("danger") == config["thresholds"].get("danger_level_m")),
)


def _run_selected_forecasts(horizons: tuple[int, ...]) -> list[dict[str, object]]:
    results: list[dict[str, object]] = []
    selected_models = training_status.get("selected_by_validation", {})
    for horizon in horizons:
        key = f"{horizon}h"
        model_name = selected_models.get(key)
        artifact = training_status.get("artifacts", {}).get(f"{key}:{model_name}") if model_name else None
        row: dict[str, object] = {"horizon_hours": horizon, "model": model_name or "Unavailable"}
        if training_status.get("status") != "complete" or not artifact or not (PROJECT / artifact["artifact"]).exists():
            row.update({"status": "No saved validation-selected model", "predicted_level_m": None})
            results.append(row)
            continue
        try:
            forecast = forecast_latest(PROJECT / artifact["artifact"], model_input_path)
            if forecast["station"] != config["study_station"] or forecast["horizon_hours"] != horizon:
                raise ValueError("Saved model station or horizon differs from the requested forecast.")
            risk = classify_level(forecast["predicted_level_m"], threshold_config)
            row.update(forecast)
            row.update(
                {
                    "model": model_name,
                    "category": risk["category"],
                    "difference_to_warning_m": risk["difference_to_warning_m"],
                    "difference_to_danger_m": risk["difference_to_danger_m"],
                    "status": "ok",
                }
            )
        except IncompleteHistory as error:
            row.update({"status": str(error), "predicted_level_m": None})
            if latest_observation is not None:
                row.update({"incomplete_history": True, "origin_time": pd.Timestamp(latest_observation["timestamp"]).isoformat()})
        except Exception as error:
            row.update({"status": str(error), "predicted_level_m": None})
        results.append(row)
    try:
        from src.database import persist_live_forecasts

        saved = persist_live_forecasts(PROJECT / "data" / "riverguard.sqlite", config["study_station"], results, threshold_config)
        for row in results:
            if row.get("status") == "ok":
                row["database_status"] = "saved" if saved else "no forecast rows saved"
    except Exception as error:
        for row in results:
            if row.get("status") == "ok":
                row["database_status"] = f"not saved: {error}"
    return results


def _display_forecast_alerts(forecasts: list[dict[str, object]]) -> None:
    for forecast in forecasts:
        if forecast.get("status") != "ok":
            continue
        horizon = forecast["horizon_hours"]
        level = float(forecast["predicted_level_m"])
        category = str(forecast["category"])
        message = f"{horizon} h point forecast: {level:.2f} m ({category}) at {forecast['forecast_time']}. This is a threshold-based research status, not an official warning."
        if category == "DANGER":
            st.error(message)
        elif category == "WARNING":
            st.warning(message)


tabs = st.tabs(["Overview", "Historical analysis", "Forecasting", "Flood risk", "Station & sources", "Model performance"])

with tabs[0]:
    st.subheader("Study station: Neamatighat · Brahmaputra")
    if latest_observation is None:
        st.markdown(
            "<div class='rg-note'><b>Observed stage series unavailable.</b> Refresh the CWC FFS Neamatighat extract and run preprocessing before using forecasts.</div>",
            unsafe_allow_html=True,
        )
    cols = st.columns(4)
    cols[0].metric("Selected river", "Brahmaputra")
    cols[1].metric("Monitoring station", "Neamatighat")
    if latest_observation is None:
        cols[2].metric("Latest observed level", "Unavailable")
        cols[3].metric("Observed risk status", "UNCONFIGURED")
    else:
        latest_level = float(latest_observation["level_m"])
        observed_risk = classify_level(latest_level, threshold_config)
        cols[2].metric("Latest observed level", f"{latest_level:.2f} m", help=str(latest_observation["timestamp"]))
        cols[3].metric("Observed risk status", observed_risk["category"])
        retrieved_at = ffs_metadata.get("retrieved_at_utc", "not recorded")
        st.caption(f"Latest CWC FFS observation: {latest_observation['timestamp']} (source clock) · feed snapshot retrieved {retrieved_at} UTC")
    if st.button("Generate 6, 12, and 24 hour forecasts from latest observation", key="overview_forecasts", type="primary"):
        st.session_state["riverguard_forecasts"] = _run_selected_forecasts((6, 12, 24))
    overview_forecasts = st.session_state.get("riverguard_forecasts", [])
    overview_by_horizon = {row.get("horizon_hours"): row for row in overview_forecasts}
    forecast_cols = st.columns(3)
    for column, horizon in zip(forecast_cols, (6, 12, 24)):
        model_name = training_status.get("selected_by_validation", {}).get(f"{horizon}h", "Not trained")
        result = overview_by_horizon.get(horizon)
        if result and result.get("status") == "ok":
            column.metric(f"Predicted {horizon} h level", f"{float(result['predicted_level_m']):.2f} m", help=f"{model_name} · target {result['forecast_time']}")
        elif result:
            column.metric(f"Predicted {horizon} h level", "Unavailable", help=str(result.get("status")))
        else:
            column.metric(f"Predicted {horizon} h level", "Generate forecast", help=f"Validation winner: {model_name}")
    if overview_forecasts:
        _display_forecast_alerts(overview_forecasts)
    st.caption("Point forecasts use only observations available at the origin; uncertainty intervals are not calibrated.")
    st.caption("Origin and target timestamps preserve the CWC source clock. The API does not identify a timezone, so forecast leads may not align with your current local clock.")
    st.caption(f"Model gate: {training_status.get('status', 'not_run')} · CWC station review: {'complete' if config['quality_control']['level_series_verified'] else 'required'}")

with tabs[1]:
    st.subheader("Neamatighat historical stage")
    if not stage_data.empty:
        date_bounds = (stage_data.timestamp.min().date(), stage_data.timestamp.max().date())
        chosen_dates = st.date_input("Historical date range", value=date_bounds, min_value=date_bounds[0], max_value=date_bounds[1])
        if isinstance(chosen_dates, tuple) and len(chosen_dates) == 2:
            start_date, end_date = chosen_dates
        else:
            start_date = end_date = chosen_dates
        historical_view = stage_data.loc[
            stage_data.timestamp.dt.date.between(start_date, end_date)
        ].copy()
        daily = historical_view.set_index("timestamp")["level_m"].resample("D").agg(["median", "max"]).dropna(how="all").reset_index()
        fig = px.line(daily, x="timestamp", y=["median", "max"], title="CWC Neamatighat stage history · daily median and maximum")
        fig.add_hline(y=selected_thresholds.get("warning", 84.54), line_dash="dash", line_color="#d99b00", annotation_text="CWC warning")
        fig.add_hline(y=selected_thresholds.get("danger", 85.54), line_dash="dash", line_color="#d64045", annotation_text="CWC danger")
        fig.add_hline(y=selected_thresholds.get("hfl", 87.47), line_dash="dot", line_color="#6b3e8e", annotation_text="Current CWC HFL")
        fig.update_layout(xaxis_title="CWC source clock", yaxis_title="Water level (m)", height=440)
        st.plotly_chart(fig, width="stretch")
        st.download_button("Download filtered hourly stage CSV", historical_view.to_csv(index=False).encode("utf-8"), file_name="neamatighat_stage_hourly.csv", mime="text/csv")
        st.download_button("Download daily stage summary CSV", daily.to_csv(index=False).encode("utf-8"), file_name="neamatighat_daily_stage_summary.csv", mime="text/csv")
        st.caption("Observed hourly bins only; missing hours are left missing. Source timestamps are retained without UTC conversion.")
    else:
        st.info("CWC FFS stage data have not been processed. Run `python -m src.cwc_ffs` and `python -m src.data_preprocessing`.")

    if not stage_data.empty:
        st.subheader("Seasonal stage profile")
        monthly = historical_view.assign(month=historical_view["timestamp"].dt.month).groupby("month")["level_m"].agg(median="median", p90=lambda values: values.quantile(0.9)).reset_index()
        mfig = px.line(monthly, x="month", y=["median", "p90"], markers=True, title="Monthly stage distribution across all available years")
        mfig.update_layout(xaxis_title="Calendar month", yaxis_title="Water level (m)", height=340)
        st.plotly_chart(mfig, width="stretch")
        historical_view = historical_view.copy()
        historical_view["season"] = historical_view.timestamp.dt.month.between(6, 9).map({True: "Monsoon (Jun-Sep)", False: "Non-monsoon"})
        seasonal_summary = historical_view.groupby("season").level_m.agg(observations="count", median="median", p90=lambda values: values.quantile(0.9), maximum="max").reset_index()
        st.dataframe(seasonal_summary, hide_index=True, width="stretch")
        daily_peaks = daily.nlargest(10, "max").sort_values("max", ascending=False)
        st.caption("Highest observed daily maxima in the selected date range")
        st.dataframe(daily_peaks, hide_index=True, width="stretch")

    level_path = RAW / "assam_river_level_2021_2025.csv"
    if level_path.exists() and st.checkbox("Inspect other Assam WRD stage gauges (identity/datum review pending)"):
        level = _read_csv_cached(str(level_path), level_path.stat().st_mtime)
        level["timestamp"] = pd.to_datetime(level["Data Acquisition Time"], format="%d-%m-%Y %H:%M", errors="coerce")
        station_names = sorted(level["Station"].dropna().unique().tolist())
        station = st.selectbox("Available local gauge", station_names)
        selected = level.loc[level["Station"] == station].sort_values("timestamp")
        visible_selected = selected.iloc[::max(1, len(selected) // 5000)] if len(selected) > 5000 else selected
        local_fig = px.scatter(visible_selected, x="timestamp", y="River Water Level Telemetry Hourly (meter)", title=f"{station}: source-reported level (unit/datum unverified)", opacity=0.55)
        local_fig.update_layout(xaxis_title="Source timestamp", yaxis_title="Source value (m as labeled)", height=400)
        st.plotly_chart(local_fig, width="stretch")
        st.download_button("Download raw station rows", selected.to_csv(index=False).encode("utf-8"), file_name="assam_stage_station_raw.csv", mime="text/csv")
        st.caption("Raw values are shown without outlier removal. These three local gauges are not the Neamatighat target.")

    rain_file = RAW / "cwc_assam_rainfall_2021_2025.csv"
    if rain_file.exists() and st.checkbox("Inspect CWC rainfall telemetry and lag diagnostics"):
        st.subheader("CWC rainfall at candidate stations")
        rain = _read_csv_cached(str(rain_file), rain_file.stat().st_mtime)
        rain["timestamp"] = pd.to_datetime(rain["Data Acquisition Time"], format="%d-%m-%Y %H:%M", errors="coerce")
        candidates = [n for n in ["Nematighat", "Goalpara", "Tezpur", "Guwahati(D.C.Court)", "Dibrugarh", "Dhubri"] if n in set(rain["Station"])]
        if candidates:
            chosen = st.selectbox("CWC rainfall gauge", candidates, key="rain_station")
            sub = rain.loc[rain["Station"] == chosen].sort_values("timestamp")
            rainfall_column = "Telemetry Hourly Rainfall (mm)"
            sub[rainfall_column] = pd.to_numeric(sub[rainfall_column], errors="coerce")
            if not stage_data.empty:
                sub = sub.loc[sub.timestamp.dt.date.between(start_date, end_date)]
            valid_count = int(sub[rainfall_column].notna().sum())
            if valid_count:
                rfig = px.scatter(sub, x="timestamp", y=rainfall_column, title=f"{chosen}: reported rainfall samples (mm)", opacity=0.55)
                rfig.update_layout(height=360)
                st.plotly_chart(rfig, width="stretch")
                rain_monthly = monthly_rainfall_summary(sub)
                st.plotly_chart(px.line(rain_monthly, x="month", y="recorded_sum", markers=True, title=f"{chosen}: recorded rainfall sum by calendar month"), width="stretch")
                st.caption(f"{valid_count:,} numeric values among {len(sub):,} source rows. Absent timestamps are unknown, not zero; this plot is exploratory, not a stage/rain causal estimate.")
            else:
                st.info(f"{chosen}: 0 numeric rainfall values among {len(sub):,} source rows. Rainfall was excluded from model training.")
            if chosen == "Nematighat" and not stage_data.empty:
                st.subheader("Rainfall and river-stage lag check")
                rainfall_for_lags = sub[["timestamp", rainfall_column]].rename(columns={rainfall_column: "rainfall_mm"})
                try:
                    lag_correlations = rainfall_stage_lag_correlations(
                        historical_view[["timestamp", "level_m"]], rainfall_for_lags
                    )
                    valid_lags = lag_correlations.dropna(subset=["pearson_r"])
                    if valid_lags.empty:
                        st.info("No lag correlation is estimable: the co-located CWC rainfall gauge has no numeric observations in the selected range. No zeros or interpolated values were substituted.")
                    else:
                        st.plotly_chart(px.bar(valid_lags, x="lag_hours", y="pearson_r", title="Rainfall at t versus observed stage change at t + lag"), width="stretch")
                        st.dataframe(valid_lags, hide_index=True, width="stretch")
                except ValueError as error:
                    st.info(f"Lag analysis unavailable: {error}")

with tabs[2]:
    st.subheader("Direct multi-horizon forecasts")
    if training_status.get("status") == "complete" and model_input_path.exists():
        selected_models = training_status.get("selected_by_validation", {})
        available_horizons = sorted(int(key.removesuffix("h")) for key in selected_models)
        if available_horizons:
            if st.button("Generate latest forecasts for all five horizons", type="primary", key="forecast_all"):
                st.session_state["riverguard_forecasts"] = _run_selected_forecasts(tuple(available_horizons))
            current_forecasts = st.session_state.get("riverguard_forecasts", [])
            if current_forecasts:
                forecast_frame = pd.DataFrame(current_forecasts)
                columns = [
                    column for column in (
                        "horizon_hours", "model", "origin_time", "forecast_time", "predicted_level_m",
                        "category", "difference_to_warning_m", "difference_to_danger_m", "uncertainty_note", "status",
                    ) if column in forecast_frame
                ]
                st.dataframe(forecast_frame[columns], hide_index=True, width="stretch")
                st.download_button(
                    "Download forecast CSV",
                    forecast_frame[columns].to_csv(index=False).encode("utf-8"),
                    file_name="riverguard_latest_forecasts.csv",
                    mime="text/csv",
                )
                _display_forecast_alerts(current_forecasts)
            st.caption("Forecasts use only values available at their origin. They are point estimates; no calibrated prediction intervals are available. The API timezone is unspecified, and target times are relative to the latest stored CWC source-clock reading.")

            st.subheader("Held-out actual versus predicted levels")
            prediction_path = PROJECT / training_status.get("test_predictions_file", "reports/model_results/test_predictions.csv")
            if prediction_path.exists():
                test_predictions = _read_csv_cached(
                    str(prediction_path), prediction_path.stat().st_mtime, ("target_time",)
                )
                horizon = st.selectbox("Test forecast horizon (hours)", available_horizons, key="forecast_test_horizon")
                selected_model = selected_models.get(f"{horizon}h")
                observed_test = test_predictions.loc[
                    (test_predictions.horizon_hours == horizon) & (test_predictions.model == selected_model)
                ].sort_values("target_time")
                if not observed_test.empty:
                    plot_data = observed_test.copy()
                    if len(plot_data) > 1500:
                        plot_data = plot_data.iloc[::max(1, len(plot_data) // 1500)]
                    fig = px.line(plot_data, x="target_time", y=["actual_m", "predicted_m"], title=f"Held-out test · {horizon} h · {selected_model}")
                    fig.update_layout(xaxis_title="Target time", yaxis_title="Water level (m)")
                    st.plotly_chart(fig, width="stretch")
                    st.caption("This chart shows the chronological holdout. It does not show training fit or a live forecast.")
                else:
                    st.info("No held-out predictions are available for this horizon and selected model.")
        else:
            st.info("No horizon has a valid trained model. Review the validation results and input coverage.")
    else:
        st.info("Forecast horizons (1, 3, 6, 12, 24 hours) are configured. Model forecasts will appear only after a reviewed gauge series passes the chronological training gate.")
    st.caption("Forecast inputs use observations available at forecast origin. Future observed rainfall is never fed into a forecast.")

with tabs[3]:
    st.subheader("Threshold-based level risk")
    a, b, c = st.columns(3)
    a.metric("CWC warning level", f"{selected_thresholds.get('warning', '—')} m")
    b.metric("CWC danger level", f"{selected_thresholds.get('danger', '—')} m")
    c.metric("CWC HFL", f"{selected_thresholds.get('hfl', '—')} m")
    if latest_observation is not None:
        risk = classify_level(float(latest_observation["level_m"]), threshold_config)
        left, center, right = st.columns(3)
        left.metric("Latest observed category", risk["category"], help=f"CWC FFS source observation at {latest_observation['timestamp']}")
        center.metric("Observed distance to danger", f"{risk['difference_to_danger_m']:.2f} m" if risk["difference_to_danger_m"] is not None else "Unavailable")
        hourly_change = _latest_hourly_change(stage_data)
        right.metric("Latest exact 1 h change", f"{hourly_change:+.3f} m" if hourly_change is not None else "Unavailable")
        if hourly_change is None:
            st.caption("Rate of rise/fall is shown only when the two latest observations are exactly one hour apart.")
    current_forecasts = st.session_state.get("riverguard_forecasts", [])
    valid_forecasts = [row for row in current_forecasts if row.get("status") == "ok"]
    if valid_forecasts:
        forecast_times = [
            (pd.Timestamp(row["forecast_time"]), float(row["predicted_level_m"]))
            for row in valid_forecasts
        ]
        warning_crossing = first_threshold_crossing(forecast_times, threshold_config, threshold="warning")
        danger_crossing = first_threshold_crossing(forecast_times, threshold_config, threshold="danger")
        warning_time, danger_time = st.columns(2)
        warning_time.metric("First forecast at/above warning", warning_crossing.isoformat() if warning_crossing else "None in generated horizons")
        danger_time.metric("First forecast at/above danger", danger_crossing.isoformat() if danger_crossing else "None in generated horizons")
        forecast_risks = pd.DataFrame(valid_forecasts)[[
            "horizon_hours", "model", "forecast_time", "predicted_level_m", "category",
            "difference_to_warning_m", "difference_to_danger_m",
        ]].sort_values("horizon_hours")
        st.dataframe(forecast_risks, hide_index=True, width="stretch")
        st.caption("Crossing time is the earliest generated forecast target at/above the threshold; intermediate hours are not interpolated.")
        _display_forecast_alerts(valid_forecasts)
    else:
        st.info("Generate forecasts in the Forecasting tab to compare future levels with station thresholds and inspect crossing times.")
    st.warning("Threshold source: CWC FFS station 019-UBDDIB. Assam WRD lists Neamatighat danger at 85.04 m; CWC uses 85.54 m. CWC FFS is selected because it is the same operational gauge series used here. CWC's live HFL value of 87.47 m differs from the 2024 appraisal's 87.37 m.")
    st.caption("Observed conditions, modelled stage forecasts, and threshold-based status are separate. These categories are not calibrated flood probabilities or official government warnings.")

with tabs[4]:
    st.subheader("Station metadata and government sources")
    st.write("**Selected station:** Neamatighat (CWC spelling; rainfall file label: Nematighat)  ")
    st.write("**River:** Brahmaputra · **District:** Jorhat · **Coordinates:** 26.86° N, 94.25° E")
    if not stage_data.empty:
        st.write(f"**Stage series:** CWC FFS station 019-UBDDIB · {len(stage_data):,} observed hourly bins · {stage_data['timestamp'].min()} to {stage_data['timestamp'].max()}")
    else:
        st.write("**Stage series:** CWC FFS Neamatighat extract not yet processed")
    st.write("**Additional CWC manual-stage resource checked:** 17 gauges in Mizoram/Meghalaya; no Assam or Neamatighat station")
    st.write("**Nearest CWC rainfall gauge:** Nematighat, approximately 0.22 km; 24,274 rows, 0 numeric values (excluded from model inputs)")
    st.write("**Stage/API check:** CWC FFS station 019-UBDDIB; 24,520 observed hourly bins in 2021–2025 (55.97% coverage); 20 June 2024 bulletin value matched at 14:00")
    st.write("**Discharge:** no Assam CWC discharge resource found in the inspected catalog")
    manifest_path = PROJECT / "data" / "metadata" / "download_manifest.json"
    if manifest_path.exists():
        manifest = pd.DataFrame(json.loads(manifest_path.read_text(encoding="utf-8")))
        manifest_columns = [column for column in ("resource_id", "agency", "dataset", "downloaded_at_utc", "local_file", "sha256", "source_url") if column in manifest]
        st.subheader("Dataset provenance and download dates")
        st.dataframe(manifest[manifest_columns], hide_index=True, width="stretch")
    inventory_path = PROJECT / "data" / "metadata" / "station_inventory.csv"
    if inventory_path.exists():
        st.subheader("Inspected station inventory")
        st.dataframe(_read_csv_cached(str(inventory_path), inventory_path.stat().st_mtime), hide_index=True, width="stretch")
    st.caption("A government data request draft remains available if you need provider confirmation of gauge-zero metadata or alternate Assam thresholds.")
    st.markdown("- [CWC Flood Forecast System](https://ffs.india-water.gov.in/)\n- [CWC station observation API](https://ffs.india-water.gov.in/iam/api/new-entry-data/specification/)\n- [CWC active station metadata API](https://ffs.india-water.gov.in/iam/api/flood-forecast-static/)\n- [NWDP Assam water level](https://nwdp.nwic.gov.in/en/dataset/river-water-level-telemetry-hourly-assam-department)\n- [NWDP Assam rainfall](https://www.nwdp.nwic.gov.in/dataset/rainfall-assam-telemetry-hourly)\n- [NWDP CWC rainfall](https://nwdp.nwic.gov.in/dataset/rainfall-cwc-telemetry-hourly)\n- [CWC Appraisal of Floods 2024](https://cwc.gov.in/sites/default/files/appraisal-report-2024-publicationcompressed.pdf)\n- [Assam WRD Flood Information System](https://waterresources.assam.gov.in/portlets/flood-information-system)\n- [CWC daily bulletin example, 20 June 2024](https://cwc.gov.in/sites/default/files/central-flood-control-room-daily-bulletins-report-2_4.pdf)")

with tabs[5]:
    st.subheader("Unseen chronological test performance")
    metrics_path = PROJECT / "reports" / "model_results" / "metrics.csv"
    if training_status.get("status") == "complete" and metrics_path.exists():
        metrics = _read_csv_cached(str(metrics_path), metrics_path.stat().st_mtime)
        st.dataframe(metrics, width="stretch")
        if not metrics.empty:
            fig = px.bar(metrics, x="horizon_hours", y="mae", color="model", barmode="group", title="Test MAE by forecast horizon")
            st.plotly_chart(fig, width="stretch")
            st.caption("Threshold exceedance precision/recall measure classification against observed CWC warning/danger levels on this test set; they are not flood probabilities.")
            event_columns = [column for column in metrics.columns if column.startswith(("warning_", "danger_"))]
            if event_columns:
                st.subheader("Warning/danger threshold exceedance performance")
                st.dataframe(metrics[["horizon_hours", "model", "selected_by_validation", *event_columns]], hide_index=True, width="stretch")
            prediction_path = PROJECT / training_status.get("test_predictions_file", "reports/model_results/test_predictions.csv")
            if prediction_path.exists():
                test_predictions = _read_csv_cached(str(prediction_path), prediction_path.stat().st_mtime, ("target_time",))
                horizons = sorted(int(value) for value in test_predictions.horizon_hours.dropna().unique())
                chosen_horizon = st.selectbox("Inspect test predictions · horizon", horizons, key="performance_horizon")
                horizon_predictions = test_predictions.loc[test_predictions.horizon_hours == chosen_horizon]
                models = sorted(horizon_predictions.model.dropna().unique())
                validation_winner = training_status.get("selected_by_validation", {}).get(f"{chosen_horizon}h")
                model_index = models.index(validation_winner) if validation_winner in models else 0
                chosen_model = st.selectbox("Inspect test predictions · model", models, index=model_index, key="performance_model")
                selected_predictions = horizon_predictions.loc[horizon_predictions.model == chosen_model].sort_values("target_time")
                if not selected_predictions.empty:
                    chart_data = selected_predictions.copy()
                    if len(chart_data) > 1500:
                        chart_data = chart_data.iloc[::max(1, len(chart_data) // 1500)]
                    actual_prediction_fig = px.line(chart_data, x="target_time", y=["actual_m", "predicted_m"], title=f"Held-out observations and forecasts · {chosen_horizon} h · {chosen_model}")
                    actual_prediction_fig.update_layout(xaxis_title="Target time", yaxis_title="Water level (m)")
                    st.plotly_chart(actual_prediction_fig, width="stretch")
                    selected_predictions = selected_predictions.assign(residual_m=selected_predictions.predicted_m - selected_predictions.actual_m)
                    residual_fig = px.histogram(selected_predictions, x="residual_m", nbins=40, title="Held-out forecast residuals")
                    st.plotly_chart(residual_fig, width="stretch")
                    st.download_button("Download held-out predictions CSV", selected_predictions.to_csv(index=False).encode("utf-8"), file_name=f"test_predictions_{chosen_horizon}h_{chosen_model.lower().replace(' ', '_')}.csv", mime="text/csv")
                importance_path = PROJECT / "reports" / "model_results" / f"feature_importance_{chosen_horizon}h.csv"
                if importance_path.exists():
                    importance = _read_csv_cached(str(importance_path), importance_path.stat().st_mtime).head(15)
                    st.subheader(f"Selected tree-model feature importance · {chosen_horizon} h")
                    st.plotly_chart(px.bar(importance.sort_values("importance"), x="importance", y="feature", orientation="h", title="Relative tree-model feature importance"), width="stretch")
                    st.caption("Feature importance is available for the selected XGBoost leads; it does not imply causality.")
    else:
        st.info("No test metrics are available yet. Training performance is never shown as test performance.")

st.divider()
st.caption("RiverGuard AI is a student research prototype; it is not an official operational flood-warning service.")
