# RiverGuard AI: Data and Stage-Model Evaluation Report

**Catalog collection:** 11 November 2026; **CWC FFS refresh:** 12 November 2026 (Asia/Kolkata)  
**Project scope:** Assam river stage, rainfall, discharge, and station flood thresholds  
**Evidence rule:** All counts and date ranges below were calculated from the downloaded CSV files. Portal “2021–2025” and “2026–2030” resource labels are catalog partitions, not claims that records cover each full calendar period.

## Executive finding

The Assam Water Resources Department NWDP stage CSVs do **not** contain the candidate Brahmaputra CWC gauges. A separate public CWC Flood Forecast System (FFS) API does provide Neamatighat (station `019-UBDDIB`): 114,138 source readings from 1978-12-30 to 2026-11-12. The API series was checked against a CWC daily bulletin: both report 85.19 m at Neamatighat on 2024-06-20 at 14:00. In the 2021–2025 modeling period, 24,520 hourly bins are observed out of 43,811 (55.97%); the largest observed gap is 38 hours. No missing values are interpolated. Stage-only comparisons were trained for 1, 3, 6, 12, and 24 hour leads; results and limitations appear below.

This is a source-verified research prototype, not a complete operational gauge review. CWC API records have no validated-value entries in this extract, no timezone label, and no separate gauge-zero/datum description. The CWC API's active warning/danger thresholds are 84.54/85.54 m and its current highest reported level is 87.47 m; Assam WRD lists danger at 85.04 m and CWC's 2024 appraisal lists HFL 87.37 m. Those conflicts remain visible in risk output. The nearest CWC rainfall gauge has no numeric rainfall observations, so rainfall was excluded.

## Government datasets located and downloaded

| Dataset | Agency / catalog | Downloaded observations | Columns and units | Direct dataset page and CSV |
|---|---|---|---|---|
| River Water Level, Telemetry Hourly, Assam Department, 2021–2025 | Assam WRD via NWIC/NWDP | 78,212 rows; 2022-01-01 20:00 to 2025-09-17 05:00; 3 station labels | `SlNo`, station and administrative identifiers, river/basin/tributary fields, coordinates, discharge-availability flag, zero-gauge/MSL metadata, acquisition time, stage in **m** | [Dataset](https://nwdp.nwic.gov.in/en/dataset/river-water-level-telemetry-hourly-assam-department) · [CSV](https://nwdp.nwic.gov.in/dataset/6273c426-32f9-4fdf-b67f-e4e7a46d8554/resource/51640870-5961-4696-b986-b744231f1c9f/download/rwl_tel_hr_assam_999_2021_2025.csv) |
| River Water Level, Telemetry Hourly, Assam Department, 2026–2030 | Assam WRD via NWIC/NWDP | 2,126 rows; 2026-05-07 20:00 to 2026-11-10 23:00; one station | Same fields; stage in **m** | [Dataset](https://nwdp.nwic.gov.in/en/dataset/river-water-level-telemetry-hourly-assam-department) · [CSV](https://nwdp.nwic.gov.in/dataset/6273c426-32f9-4fdf-b67f-e4e7a46d8554/resource/847f5630-f231-46c0-922d-0f2f379a5cb8/download/rwl_tel_hr_assam_999_2026_2030.csv) |
| Assam Water Department rainfall, 2021–2025 | Assam WRD via NWIC/NWDP | 74,560 rows; 2021-06-25 14:15 to 2025-12-22 22:00; 49 station labels | Station/administrative/geographic fields, acquisition time, hourly rainfall in **mm** | [Dataset](https://www.nwdp.nwic.gov.in/dataset/rainfall-assam-telemetry-hourly) · [CSV](https://nwdp.nwic.gov.in/dataset/7c8adfd6-2f7e-4bcc-b23d-f22a815e4b3c/resource/ed78ae27-56c8-4f12-a843-0654ee3a696b/download/rainfall_tel_hr_assam_as_2021_2025.csv) |
| Assam Water Department rainfall, 2026–2030 | Assam WRD via NWIC/NWDP | 5,231 rows; 2026-01-14 05:00 to 2026-11-10 00:00; 39 station labels | Same fields; hourly rainfall in **mm** | [Dataset](https://www.nwdp.nwic.gov.in/dataset/rainfall-assam-telemetry-hourly) · [CSV](https://nwdp.nwic.gov.in/dataset/7c8adfd6-2f7e-4bcc-b23d-f22a815e4b3c/resource/e72d7889-0ab9-494f-8e6c-e5a85b71c9fb/download/rainfall_tel_hr_assam_as_2026_2030.csv) |
| CWC Assam rainfall, 2021–2025 | CWC via NWIC/NWDP | 137,659 rows; 2021-01-01 04:00 to 2025-12-30 01:00; 40 station labels | Station/administrative/geographic fields, acquisition time, hourly rainfall in **mm** | [Dataset](https://nwdp.nwic.gov.in/dataset/rainfall-cwc-telemetry-hourly) · [CSV](https://nwdp.nwic.gov.in/dataset/792f0818-bedf-42ab-a119-dc7002ceb312/resource/1f77001d-77b2-4d2d-a5af-b20168b9d517/download/rainfall_tel_hr_cwc_as_2021_2025.csv) |
| CWC Assam rainfall, 2026–2030 | CWC via NWIC/NWDP | 1,983 rows; 2026-01-01 01:00 to 2026-10-21 05:00; 17 station labels | Same fields; hourly rainfall in **mm** | [Dataset](https://nwdp.nwic.gov.in/dataset/rainfall-cwc-telemetry-hourly) · [CSV](https://nwdp.nwic.gov.in/dataset/792f0818-bedf-42ab-a119-dc7002ceb312/resource/f9dab5a8-4be1-4fa7-ba46-d08555a6653f/download/rainfall_tel_hr_cwc_as_2026_2030.csv) |
| CWC Arunachal Pradesh discharge, 1970–2025 | CWC via NWIC/NWDP | 521,703 rows; actual file observations 2000-01-10 04:13 to 2025-09-22 15:00; 14 station labels | Station/administrative/geographic fields, acquisition time, discharge in **m³/s** | [Dataset](https://nwdp.nwic.gov.in/dataset/river-discharge-telemetry-hourly-central-water-commission-cwc) · [CSV](https://nwdp.nwic.gov.in/dataset/aee818d7-2cb6-4790-aa3c-126a72621170/resource/9c755c40-389e-4f5d-92c6-b936d28e51b3/download/river_discharge_tele_hr_cwc_ar_1970_2025.csv) |
| CWC Arunachal Pradesh discharge, 2026–2030 | CWC via NWIC/NWDP | 290,723 rows; 2026-01-01 00:00 to 2026-10-21 13:45; 13 station labels | Same fields; discharge in **m³/s** | [Dataset](https://nwdp.nwic.gov.in/dataset/river-discharge-telemetry-hourly-central-water-commission-cwc) · [CSV](https://nwdp.nwic.gov.in/dataset/aee818d7-2cb6-4790-aa3c-126a72621170/resource/9a7feb81-191e-45df-b808-cd9523a97356/download/river_discharge_tele_hr_cwc_ar_2026_2030.csv) |
| CWC manual hourly stage, “Minor rivers draining into Myanmar and Bangladesh,” 2021–2025 | CWC via NWIC/NWDP | 300,302 rows; 2021-01-01 08:00 to 2025-01-14 18:00; 17 station labels (15 Mizoram, 2 Meghalaya) | Station/geography/river fields, acquisition time, manual water level in **m** | [Dataset resource](https://nwdp.nwic.gov.in/dataset/d951a09c-6cf8-470e-be77-e80116f13d34/resource/94690581-fed1-4536-9d95-2fe358c5dcc9) · [CSV](https://nwdp.nwic.gov.in/dataset/d951a09c-6cf8-470e-be77-e80116f13d34/resource/94690581-fed1-4536-9d95-2fe358c5dcc9/download/rwl_manual_hr_cwc_28_2021_2025.csv) |
| CWC Flood Forecast System Neamatighat HHS observations | CWC FFS public API | 114,138 rows; 1978-12-30 08:00 to 2026-11-12 13:00; station `019-UBDDIB` | Source stage value in **m** after a CWC bulletin cross-check; API datatype `HHS`; validated value is empty in the extract | [CWC FFS](https://ffs.india-water.gov.in/) · [Observation API endpoint](https://ffs.india-water.gov.in/iam/api/new-entry-data/specification/) |

The portal describes the Assam and CWC rainfall resources as telemetry hourly data and exposes CSV/API formats. Timestamps in downloaded files are formatted `DD-MM-YYYY HH:MM`; the source does not label a timezone in the CSV schema, so the project preserves them as naive source-clock timestamps. Never convert them to UTC until NWIC confirms the clock convention.

### CWC FFS Neamatighat stage series

`src/cwc_ffs.py` requests station `019-UBDDIB` and datatype `HHS`, preserves source `dataValue` plus the (empty) `dataValidatedValue`, and omits API `userId`, `clientIpAddress`, reception metadata, and class labels. The raw extract is `data/raw/cwc_ffs_neamatighat_hhs.csv`; station/source details and retrieval time are recorded in `data/metadata/cwc_ffs_neamatighat_metadata.json` and `download_manifest.json`. Processing reduces same-hour readings by median and retains only observed hours.

| Window | Observed hourly bins | Hours in first-to-last range | Coverage | Largest gap |
|---|---:|---:|---:|---:|
| 2021–2025 | 24,520 | 43,811 | 55.97% | 38 h |

There are no missing numeric `dataValue` entries among the 114,138 returned source rows, but none of the rows has a populated validated value. This extract therefore uses the returned CWC source value. A CWC daily bulletin lists Neamatighat at 85.19 m on 2024-06-20 at 14:00; the API value at that timestamp is also 85.19 m. This cross-check supports station/time/unit interpretation, but it does not document timezone or the gauge's independent vertical zero. The latest retrieval was at 2026-11-12 13:07:41 UTC, with the latest observation stamped 2026-11-12 13:00 on the CWC source clock. As the API timezone is unspecified, the delivery delay cannot be reliably translated into local time. Forecast timestamps remain source-clock times; refresh the source and verify its clock before interpreting a dashboard forecast against current local time.

## Neamatighat stage EDA

Reproducible figures and summary tables are created by `python -m src.eda` and the first exploration notebook. Across the processed 1978–2026 hourly series there are 108,009 observed hourly bins; the median is 84.36 m, the 90th percentile is 85.58 m, and the maximum is 87.47 m at 2024-07-01 02:00 on the preserved CWC source clock. These are descriptive gauge values, not datum-adjusted elevations. The observed median is 84.845 m in June–September versus 82.890 m in other months. The 2021–2025 annual coverage varies from 53.25% to 56.75%. Among 91,394 pairs of exactly consecutive observed hours, the largest one-hour rise is 3.61 m and the largest fall is −3.69 m; these abrupt changes remain visible for provider review and were not deleted.

The co-located CWC Nematighat rainfall resource has zero numeric measurements, so rainfall seasonality and rainfall-stage lag correlation are not estimable. The lag routine uses exact timestamp pairs and leaves unmatched or missing hours unavailable; it produces zero usable lag pairs for this extract. No correlation value was imputed. Generated stage figures include daily history, monthly stage profile, monsoon comparison, hourly rise/fall, annual coverage, and the ten largest daily maxima in `reports/figures/`. Numeric summaries are in `reports/stage_eda_summary.csv`, `reports/stage_annual_coverage.csv`, and `reports/rainfall_stage_lag_correlations.csv`.

## Stage gauge inventory actually present in Assam RWL CSV

“Hourly coverage” is the share of clock hours between each station’s first and last observation that contain at least one unique timestamp, before imputation. Gaps are kept missing. Distances use station coordinates and the haversine formula. Rain gauge data counts are source rows, not guaranteed complete hourly coverage.

| Assam stage gauge | River field / district | Coordinates | Raw rows / unique timestamps | Observed range | Hourly coverage | Co-located Assam WR rainfall |
|---|---|---:|---:|---|---:|---|
| NH15 Crossing Fakirpara Tangni | `-` / Darrang | 26.508333, 92.116389 | 36,460 / 25,831 | 2022-01-01 to 2025-09-17 | 79.45% | Exact station-name/location match; 1,614 rows, 2022-03-24 to 2025-04-23 |
| NH17 Crossing Boko | `-` / Kamrup Metropolitan | 25.977500, 91.234167 | 25,254 / 20,696 | 2022-02-25 to 2025-05-07 | 68.74% | Exact station-name/location match; 2,234 rows, 2022-02-25 to 2025-04-09 |
| NH15 Crossing Dhansirighat | `-` / Udalguri | 26.695833, 92.257778 | 16,498 / 15,329 | 2022-02-26 to 2025-06-28 | 52.45% | Exact station-name/location match; 160 rows, 2022-02-28 to 2023-07-07 |

The station listed with the most observations (Fakirpara Tangni) is only a **pipeline prototype**, not the selected flood-warning gauge. Its water-level values reach 871.863 m; Boko reaches 1,018.645 m; both contain a small number of values above 200 m. These values are not deleted or rescaled. `River` is `-` and the two gauge-reference columns are zero, so the actual river, unit scaling, and vertical datum need provider confirmation. The Dhansirighat series also changes from a low single-digit range to roughly 30–81 m, which needs a station-history/unit audit.

All three stage files contain duplicate timestamps. For example, the historic Fakirpara series has 10,629 rows beyond its 25,831 unique timestamps, and Boko has 4,558. The source retains hourly and sub-hour samples; timestamps are not a perfectly regular hourly grid. The preprocessing script records duplicate counts, first reduces repeated readings at the exact same timestamp by median, then uses the hourly median for stage, sums rainfall after exact-timestamp deduplication, and averages within-hour discharge rates. It preserves gaps.

## Candidate Brahmaputra gauges, rainfall, discharge, and thresholds

The candidate station metadata and station-specific flood levels below come from the CWC 2024 appraisal table. Rainfall availability was checked against the downloaded CWC Assam CSV. Distances are approximate straight-line distances between the candidate gauge coordinates and the nearest CWC rainfall gauge coordinates.

| Candidate gauge | CWC coordinates | Matching RWL in downloaded Assam stage data? | Nearest CWC rain gauge (distance; rows; date range) | Direct CWC discharge? | CWC warning / danger / HFL (m) |
|---|---:|---|---|---|---:|
| Dibrugarh | 27.49, 94.85 | No | Dibrugarh (5.89 km; 4,168; 2021-01 to 2022-05) | No Assam discharge resource located | 104.70 / 105.70 / 106.48 |
| Neamatighat (CWC rainfall label: Nematighat) | 26.86, 94.25 | No in NWDP Assam CSV; available through CWC FFS API | Nematighat (0.22 km; 24,274 rows, **0 numeric**; 2021-01 to 2025-12) | No Assam discharge resource located | 84.54 / 85.54 / 87.37 (2024 appraisal) |
| Tezpur | 26.62, 92.80 | No | Tezpur (0.55 km; 9,486; 2021-01 to 2023-08) | No Assam discharge resource located | 64.23 / 65.23 / 66.59 |
| Guwahati D.C. Court | 26.19, 91.74 | No | Guwahati(D.C.Court) (0.61 km; 7,157; 2021-01 to 2022-11) | No Assam discharge resource located | 48.68 / 49.68 / 51.46 |
| Goalpara | 26.20, 90.65 | No | Goalpara (2.34 km; 21,162; 2021-01 to 2025-02) | No Assam discharge resource located | 35.27 / 36.27 / 37.43 |
| Dhubri | 26.01, 89.99 | No | Dhubri (4.74 km; 4,961; 2021-01 to 2022-08) | No Assam discharge resource located | 27.62 / 28.62 / 30.37 |

The CWC FFS active station metadata gives Neamatighat warning 84.54 m and danger 85.54 m (effective 2020-08-27), and highest reported level 87.47 m (2024-07-01). The 2024 CWC appraisal instead lists HFL 87.37 m; Assam WRD's Flood Information System lists danger at 85.04 m. The dashboard uses the active CWC FFS thresholds because the modeled stage series is from that same CWC gauge, while displaying the disagreement. Dhubri HFL is listed as 30.36 m by Assam WRD and 30.37 m by CWC, likely a rounding difference. These threshold values are never transferred to the three downloaded bridge gauges.

The separate Assam Water Department rainfall CSV also contains nearby gauges for every CWC candidate. The nearest stations and source-row counts are: Dibrugarh WR Office (6.55 km; 1,563), Kokila Mukh for Neamatighat (9.38 km; 1,380), Silgat WR office for Tezpur (12.67 km; 2,998), Pandu WR Dept Office for Guwahati (7.22 km; 1,150), Goalpara_1 (4.24 km; 1,506), and Dhubri WR Sub Division (2.70 km; 1,329). These are nearest-gauge matches by coordinates, not assurances of upstream basin representativeness.

The inspected CWC hourly discharge catalog listed an Arunachal Pradesh resource (not an Assam resource) and several other states. Its Arunachal download has 14 station labels but `River` is `-` throughout; some coordinate metadata are inconsistent with the named state. No candidate Assam gauge has an observed discharge series in the downloaded CWC resources. Upstream discharge should only be used after its river/station identity and routing relationship are verified.

The separately inspected CWC **manual hourly level** group “Minor rivers draining into Myanmar and Bangladesh” contains 300,302 rows at 17 stations from Mizoram and Meghalaya, spanning 2021-01-01 to 2025-01-14. The closest station in that file to Neamatighat is MAT SEKAWI in Mizoram, approximately 263.8 km away; the file includes no Neamatighat alias and no Assam station. This resource is retained and processed for a complete source audit, but it is excluded from target-station training because its gauges are outside the study state and hydrologic target.

## Rainfall/stage matching and combination risks

1. **Separate source paths:** CWC's inspected NWDP hourly river-level catalog has no Assam/Brahmaputra stage resource, and the Assam Department CSV has three different station labels. The target record was instead retrieved from CWC FFS public API station `019-UBDDIB` and cross-checked to a CWC bulletin.
2. **Sparse and nonuniform observations:** catalog labels say hourly, while files include missing hours, duplicate times, and sub-hour measurements. Rainfall rows should not be interpreted as zero during absent periods.
3. **Clock semantics:** the CSV timestamp has no explicit timezone. Preserve it as a naive source clock; do not align to IMD/ERA5 until timezone conventions are known.
4. **Rainfall is unusable in this run:** the co-located CWC Nematighat gauge has 24,274 source rows and zero numeric measurements in the 2021–2025 file; the checked CWC candidate gauges similarly have empty value columns. The closest Assam WRD rainfall gauge, Kokila Mukh (about 9.38 km away), has suspicious extreme values (including 7,428,460,000) and requires provider/unit/sentinel review. Rainfall was omitted from the model. Even a near gauge would not necessarily represent upstream basin-average precipitation; no future observed rainfall may be supplied to a forecast.
5. **Station alias and datum:** `Neamatighat`/`Nematighat` is an apparent alias supported by matching coordinates. The Assam RWL file provides no such gauge, and its zero gauge/MSL columns do not establish datum.
6. **Potential invalid/mixed-unit stage values:** extreme values and level-range regime changes require review with the data provider. Statistical flags are for inspection only; they are not grounds to silently remove flood peaks.
7. **Threshold discrepancies:** use the exact station and document the selected agency/source version. This prototype uses active CWC FFS values for its matching CWC gauge and displays conflicting Assam WRD/appraisal values alongside them.
8. **Rainfall forecast inputs:** rainfall telemetry is observed history, not a forecast. Multi-hour forecasting currently uses stage lags and calendar terms; only observed rainfall available at forecast origin can be considered.

## Stage-only model experiment

The 2021-01-01 through 2025-12-31 modeling window uses exact observed stage targets at each configured lead. Samples require an observed stage at the forecast origin and an observed stage at the exact target timestamp; there is no interpolation. For this run, TensorFlow was installed, so the LSTM could be evaluated. Its 24-step inputs require 24 consecutive hourly rows with complete features; all candidate models were restricted to those same eligible forecast origins within each horizon. This gives every candidate the same chronological 70% train, 15% validation, and 15% held-out test samples per lead. The LSTM predicts the future stage change relative to the observed origin stage, then converts predictions back to absolute stage for scoring. The small declared parameter grids are selected on validation MAE. The table reports the validation-selected model, its held-out results, the test persistence baseline MAE, and error on test targets at or above the active CWC warning level (84.54 m).

| Lead | Model selected on validation | Validation MAE (m) | Test n | Test MAE (m) | Test RMSE (m) | Persistence test MAE (m) | High-water test n / MAE (m) |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1 h | Persistence | 0.00606 | 3,154 | 0.00820 | 0.01848 | 0.00820 | 1,504 / 0.01112 |
| 3 h | XGBoost | 0.01312 | 3,152 | 0.01570 | 0.03166 | 0.02382 | 1,502 / 0.01924 |
| 6 h | XGBoost | 0.02546 | 3,149 | 0.02981 | 0.05915 | 0.04690 | 1,501 / 0.03864 |
| 12 h | LSTM | 0.04972 | 3,145 | 0.06212 | 0.11704 | 0.09115 | 1,505 / 0.08364 |
| 24 h | LSTM | 0.09974 | 3,137 | 0.12684 | 0.22765 | 0.17194 | 1,519 / 0.16927 |

### High-water and threshold-exceedance evaluation

High-water MAE is computed for test targets at or above the warning level (84.54 m). Danger-stage MAE uses targets at or above 85.54 m. Precision/recall/F1 classify each exact test target as above or below the corresponding CWC threshold; they do not measure multi-hour event detection or represent flood probabilities.

| Lead | Danger-stage n / MAE (m) | Warning-level F1 | Danger precision | Danger recall | Danger F1 |
|---:|---:|---:|---:|---:|---:|
| 1 h | 131 / 0.0284 | 0.995 | 0.985 | 0.985 | 0.985 |
| 3 h | 131 / 0.0587 | 0.988 | 0.985 | 0.977 | 0.981 |
| 6 h | 131 / 0.1157 | 0.977 | 0.947 | 0.954 | 0.951 |
| 12 h | 131 / 0.2381 | 0.950 | 0.870 | 0.870 | 0.870 |
| 24 h | 131 / 0.5639 | 0.911 | 0.760 | 0.702 | 0.730 |

The 1 h validation winner is Persistence, although Random Forest, LSTM, and Linear Regression have lower test MAE. The 12 h validation winner is LSTM, while XGBoost has marginally lower test MAE (0.06190 m versus 0.06212 m). These candidates remain unselected because the final test period is not used to choose a model. The selected models beat persistence at 3–24 h in this holdout, and tie it at 1 h. Results are consistent with a smooth stage series and should not be read as evidence of reliable flood-event warning skill. The test period is the final chronological portion of the 2021–2025 target samples; exact split cutoffs by horizon are recorded in `reports/model_results/metrics.csv`. No confidence interval or calibrated prediction interval is produced. Full per-model test results and predictions are in `reports/model_results/metrics.csv` and `test_predictions.csv`.

## Source investigation notes

- **NWDP/NWIC:** downloaded and inspected Assam level (2021–2025, 2026–2030), Assam rainfall (2021–2025, 2026–2030), CWC Assam rainfall (2021–2025, 2026–2030), CWC Arunachal discharge (1970–2025, 2026–2030), and the CWC regional manual-hourly level resource (2021–2025). The actual record ranges and schema are in `data/metadata/resource_audit.csv` and `data/metadata/download_manifest.json`.
- **CWC:** the inspected NWDP telemetry catalog lacks a Brahmaputra stage resource, and its separate manual-hourly regional group contains only Mizoram and Meghalaya gauges. The public CWC FFS API at `https://ffs.india-water.gov.in/iam/api/new-entry-data/specification/` returned Neamatighat HHS records for station `019-UBDDIB`; the 2024-06-20 14:00 value matches the CWC daily bulletin. The API's station metadata provides current CWC warning/danger levels and highest reported level.
- **Assam WRD daily bulletins:** the department's indexed archive lists individual daily bulletins for May–August 2018 and May–October 2019. Example bulletins contain date/time, station stage, reported trend, and rainfall for Neamatighat and other gauges. These are potentially useful for event-level checks, but this audit did not merge OCR/PDF snapshots into a continuous modeling series. The current archive landing route returned 404 when opened; a direct 2019 bulletin remains accessible.
- **Flood Forecasting System:** the CWC FFS public portal/API was accessed directly. The sanitized response and request metadata are stored locally; refresh it with `python -m src.cwc_ffs`.
- **Assam WRD:** Flood Information System page supplies river-wise danger levels and highest flood levels; it does not provide the missing candidate-stage time series in this investigation.
- **Official data request route:** Assam WRD states that non-classified hydrological data can be requested through the department's prescribed form/process. CWC publishes a General Hydro-Meteorological Data Request Form that asks for gauge site, river, frequency/period, user category and proof, purpose justification, and an authorized collector; it also includes a release undertaking. A fill-in request draft is available at `data/external/official_data_request_draft.md`. No request has been submitted, and the institute/supervisor must confirm applicant category and publication permissions.
- **IMD:** the official API reference documents AWS/ARG, district rainfall, and forecast endpoints. IMD’s Data Service Portal provides an official route for historical meteorological data; no station-hourly historical extract was downloaded. IMD registration or a data request may be necessary. IMD daily products are not a substitute for hourly co-located gauge rainfall.
- **ERA5/Copernicus:** ERA5 single-level reanalysis is an optional hourly gridded source from 1940 onward at 0.25-degree atmospheric resolution and is updated daily. It can supplement spatial rainfall after gauge matching, but requires a CDS account/API workflow and is not a replacement for observed river stage.

## Recommended station and next provider review

Neamatighat remains the appropriate first gauge for this prototype because it is on the Brahmaputra mainstem and the CWC FFS API supplies a long stage history with matching operational thresholds. Stage-only chronological baselines and ML models have been fitted; see `reports/model_results/metrics.csv`. The next provider/supervisor review should confirm HHS datatype semantics, timezone, gauge-zero/datum history, API value validation status, and the conflict between active CWC and Assam WRD danger values. No data request has been submitted. The existing request draft is available if official clarification or redistribution permission is required.

## Implementation plan

1. Preserve raw files and SHA-256 provenance; refresh NWDP resources with `python -m src.data_collection` and Neamatighat with `python -m src.cwc_ffs`.
2. Run `python -m src.data_preprocessing` to build observed-hour medians/sums with duplicate counts and no gap filling.
3. Run `python -m src.data_discovery` to rebuild the source/station audit, missingness report, and station inventory.
4. Confirm station identity, `HHS` meaning, gauge datum, timestamp clock, and source value-validation status with CWC; do not silently delete flood peaks.
5. Keep the current stage-only model until rainfall units, sentinels, missingness, and upstream representativeness are verified.
6. Compare against persistence and retain the final chronological test interval untouched. Metrics already in the report are from the 2021–2025 window.
7. Continue to show both CWC FFS and Assam WRD threshold values. Threshold crossings remain modeled gauge-level crossings, not guaranteed flood events or official warnings.
8. Run the local Streamlit dashboard and test the data pipeline, risk engine, and forecast interfaces.

## Official references

- [NWDP/NWIC Assam river-water-level dataset](https://nwdp.nwic.gov.in/en/dataset/river-water-level-telemetry-hourly-assam-department)
- [NWDP/NWIC Assam rainfall dataset](https://www.nwdp.nwic.gov.in/dataset/rainfall-assam-telemetry-hourly)
- [NWDP/NWIC CWC rainfall dataset](https://nwdp.nwic.gov.in/dataset/rainfall-cwc-telemetry-hourly)
- [NWDP/NWIC CWC discharge dataset](https://nwdp.nwic.gov.in/dataset/river-discharge-telemetry-hourly-central-water-commission-cwc)
- [NWDP/NWIC CWC river-water-level dataset](https://nwdp.nwic.gov.in/en/dataset/river-water-level-telemetry-hourly-central-water-commission-cwc)
- [NWDP/NWIC CWC manual hourly stage resource: minor rivers draining into Myanmar and Bangladesh](https://nwdp.nwic.gov.in/dataset/d951a09c-6cf8-470e-be77-e80116f13d34/resource/94690581-fed1-4536-9d95-2fe358c5dcc9)
- [CWC Appraisal of Floods 2024](https://cwc.gov.in/sites/default/files/appraisal-report-2024-publicationcompressed.pdf)
- [CWC Flood Forecast System](https://ffs.india-water.gov.in/)
- [CWC FFS station observation API](https://ffs.india-water.gov.in/iam/api/new-entry-data/specification/)
- [CWC daily forecast bulletin example, 8 October 2024](https://cwc.gov.in/sites/default/files/cfcrcwcdfb08.10.2024.pdf)
- [Assam WRD Daily Flood Bulletin archive](https://waterresources.assam.gov.in/information-services/daily-flood-bulletin)
- [Assam WRD daily bulletin example, 27 September 2019](https://waterresources.assam.gov.in/sites/default/files/swf_utility_folder/departments/wr_webcomindia_org_oid_3/menu/information_and_services/27.09.19.pdf)
- [Assam WRD Flood Information System](https://waterresources.assam.gov.in/portlets/flood-information-system)
- [Assam WRD: how to acquire hydrological data](https://waterresources.assam.gov.in/how-to/acquire-information-on-hydrological-data)
- [CWC General Hydro-Meteorological Data Request Form](https://cwc.gov.in/sites/default/files/data-requisitionform.pdf)
- [IMD Official Data Access Portal](https://api.imd.gov.in/public/)
- [IMD API reference](https://api.imd.gov.in/public/api_reference.html)
- [Copernicus Climate Data Store: ERA5 hourly single levels](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels?tab=overview)
