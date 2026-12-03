# B.Tech Project Report Draft

## Project title

Machine Learning-Based River Water Level Forecasting for Flood Prediction and Early Warning: A RiverGuard AI study for Assam

## Abstract

This project evaluates short-horizon river stage forecasting at CWC Neamatighat on the Brahmaputra using the CWC Flood Forecast System (FFS) public API. The downloaded HHS series contains 114,138 source readings from 1978-12-30 to 2026-11-12. The 2021–2025 modeling period has 24,520 observed hourly bins (55.97% coverage); gaps are retained. A 20 June 2024 CWC daily bulletin reports 85.19 m at 14:00, matching the API value. Chronological direct-horizon comparisons were fitted at 1, 3, 6, 12, and 24 hours. For this TensorFlow-enabled run, every candidate used the same origins per lead, each with a complete 24-hour feature sequence. Validation selected persistence for 1 h, XGBoost for 3 and 6 h, and LSTM for 12 and 24 h. Their held-out MAEs range from 0.0082 m (1 h) to 0.1268 m (24 h); selected models beat persistence at 3–24 h and tie it at 1 h. Rainfall was omitted because the co-located CWC gauge has 24,274 source rows but zero numeric measurements. This is a stage-only, one-gauge research result, not an operational warning service.

## 1. Introduction and motivation

Flooding in Assam depends on monsoon rainfall, upstream runoff, channel conditions, and flood-wave travel along the Brahmaputra and its tributaries. A short-horizon stage forecast may help interpret changing river conditions, but a single-gauge forecast is not equivalent to flood inundation prediction. The engineering challenge is therefore twofold: obtain a station-consistent historic stage series and evaluate forecasts without temporal leakage.

## 2. Problem statement

Build and evaluate a reproducible system that predicts future stage at an Assam gauge from observations available at forecast time, and reports proximity to gauge-specific warning/danger thresholds. The Assam Department NWDP file does not include the selected Brahmaputra gauge, but the CWC FFS API provides Neamatighat stage observations. The series passed station-identity and stage-value cross-checks for this prototype; timezone and independent gauge-zero metadata remain undocumented and are retained as limitations.

## 3. Objectives

1. Catalogue government stage, rainfall, discharge, forecast, and threshold sources.
2. Establish a station inventory and select a gauge using data coverage, threshold availability, and rainfall relevance.
3. Validate timestamps, units, datum, duplicate behavior, gaps, and outliers before model fitting.
4. Compare direct-horizon models using chronological train, validation, and test periods.
5. Evaluate overall and high-water-event error without claiming operational flood prediction.
6. Present data provenance, forecasts, model performance, and threshold status through a Streamlit dashboard.

## 4. Study area and station selection

The study area is the Brahmaputra system in Assam. CWC lists Neamatighat (station `019-UBDDIB`) at approximately 26.8606° N, 94.2517° E. Its FFS API supplies stage readings and station thresholds. The CWC rainfall station Nematighat is approximately 0.22 km away, but its 24,274 source rows in the downloaded 2021–2025 file contain no numeric rainfall values. A nearby Assam WRD rainfall gauge has extreme suspicious values and is not used. CWC FFS danger is 85.54 m; Assam WRD lists 85.04 m. The dashboard displays this difference and labels its selected source.

## 5. Data and provenance

The source audit is in [dataset_report.md](dataset_report.md), `data/metadata/resource_audit.csv`, and `data/metadata/download_manifest.json`. The CWC FFS raw extract is `data/raw/cwc_ffs_neamatighat_hhs.csv`; station metadata and the retrieval time are in `data/metadata/cwc_ffs_neamatighat_metadata.json`. CWC `dataValue` is used because all `dataValidatedValue` entries are empty. A bulletin stage observation cross-checks the value and time interpretation. The API does not identify a timezone or independent gauge zero, so timestamps are retained as naive CWC clock values. Rainfall values are not assumed zero during absent or empty hours.

## 6. Preprocessing methodology

The pipeline parses source timestamps, standardizes stage/rainfall/discharge columns, sorts chronologically, reports exact duplicates, summarizes repeated timestamps by median, uses an hourly stage median, sums rainfall increments after exact-timestamp deduplication, averages within-hour discharge rates, and leaves missing hours as missing. The Neamatighat series has 24,520 observed hourly bins over 43,811 possible hours in 2021–2025 (55.97%); its maximum observed gap is 38 hours. No gap filling or outlier deletion is applied. Forecast targets require observed stage at the exact origin and exact lead time.

## 7. Exploratory data analysis

The processed Neamatighat series contains 108,009 observed hourly bins across its available 1978–2026 range. Its observed median is 84.36 m, 90th percentile is 85.58 m, and maximum is 87.47 m at 2024-07-01 02:00 on the preserved CWC source clock. The June–September median is 84.845 m compared with 82.890 m in other months. During 2021–2025, annual hourly coverage ranges from 53.25% to 56.75%. These are descriptive gauge readings; no datum correction or gap filling was applied.

The EDA saves daily stage history, monthly stage profile, monsoon versus non-monsoon comparison, annual coverage, highest daily maxima, and exact consecutive-hour rise/fall plots in `reports/figures/`. A one-hour change is calculated only for adjacent observed timestamps exactly one hour apart. Among 91,394 such pairs across the full series, the largest rise is 3.61 m and the largest fall is −3.69 m; these values are retained for source review. The co-located rainfall extract has no numeric observations, so rainfall-stage lag correlation cannot be estimated. `reports/rainfall_stage_lag_correlations.csv` records zero usable pairs for each 1–24 hour lag.

## 8. Feature engineering and forecasting design

For each forecast origin, stage values at the current time and lags (1, 3, 6, 12, 24 h), rolling stage statistics, level changes, calendar terms, and optional verified past rainfall features are created. Targets are exact stage observations at t+1, t+3, t+6, t+12, or t+24 hours; no interpolation is used to create targets. Future observed rainfall is excluded. A direct model is fit per horizon.

## 9. Models and evaluation

Comparisons include a persistence baseline, Linear Regression, Random Forest, XGBoost, and a compact LSTM. Samples require observed stage at the origin and at the exact target time; origin features include current stage, stage lags, rolling stage summaries, stage changes, and calendar terms. Rainfall features are absent. The LSTM uses the preceding 24 complete hourly feature rows and predicts target-stage change relative to the observed origin stage; predictions are restored to absolute stage before scoring. Its architecture is a 16-unit LSTM, 0.1 dropout, a ReLU dense layer with 8 units, and a single linear output, trained with Adam and MAE loss. Validation uses early stopping (maximum 12 epochs, batch size 512, no shuffling). The Random Forest grid has two declared tree/leaf/feature configurations; XGBoost tests 300 trees at depth 3 and learning rate 0.05, and 500 trees at depth 4 and learning rate 0.03. To compare fairly when TensorFlow is available, all candidate methods use the same eligible origin and target samples within each horizon. For each lead, the earliest 70% of ordered target samples train the candidates, the next 15% select hyperparameters/model by MAE, and the final 15% provide a held-out test. Test targets are not used for model selection. Performance is reported with MAE, RMSE, R², warning/danger threshold-exceedance precision/recall/F1, and high-water MAE. MAPE is omitted because the API does not document an independent gauge-zero datum; adding a constant offset to stage would change MAPE without changing forecast errors in metres. No confidence or prediction intervals are calibrated.

## 10. Flood-risk assessment

Risk is a deterministic comparison of an observed or predicted stage with the active CWC FFS thresholds: warning 84.54 m and danger 85.54 m, effective 2020-08-27. The API's highest reported level is 87.47 m, while CWC's 2024 appraisal lists HFL 87.37 m; Assam WRD independently lists danger at 85.04 m. RiverGuard uses the active CWC FFS values because the stage series comes from the same gauge, while displaying both conflicts. It does not infer flood probability. A modeled threshold crossing is not a guaranteed flood or government warning.

## 11. Dashboard and software architecture

The dashboard is built with Streamlit and Plotly. It offers a date-filtered historical view with downloadable hourly/daily summaries, on-demand forecasts for all configured leads, test-period actual-versus-predicted plots, model metrics and feature importance, threshold margins, and discrete warning/danger crossing estimates. It saves successful live forecasts and risk assessments in SQLite. Python modules separate collection, preprocessing, discovery, feature creation, model evaluation, forecast inference, flood risk, and SQLite persistence. Raw data are immutable; generated hourly tables and model artifacts are separate.

## 12. Results and discussion

The validation-selected models and their results on the final chronological test split are:

| Lead | Selected model | Validation MAE (m) | Test n | Test MAE (m) | Test RMSE (m) | Persistence test MAE (m) | High-water n / MAE (m) |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1 h | Persistence | 0.00606 | 3,154 | 0.00820 | 0.01848 | 0.00820 | 1,504 / 0.01112 |
| 3 h | XGBoost | 0.01312 | 3,152 | 0.01570 | 0.03166 | 0.02382 | 1,502 / 0.01924 |
| 6 h | XGBoost | 0.02546 | 3,149 | 0.02981 | 0.05915 | 0.04690 | 1,501 / 0.03864 |
| 12 h | LSTM | 0.04972 | 3,145 | 0.06212 | 0.11704 | 0.09115 | 1,505 / 0.08364 |
| 24 h | LSTM | 0.09974 | 3,137 | 0.12684 | 0.22765 | 0.17194 | 1,519 / 0.16927 |

High-water MAE includes targets at or above the 84.54 m CWC warning threshold. For danger-level targets (at least 85.54 m), the selected-model test sample contains 131 targets per lead; danger-stage MAE rises from 0.0284 m at 1 h to 0.5639 m at 24 h. Warning-threshold F1 ranges from 0.995 to 0.911; danger-threshold F1 ranges from 0.985 to 0.730. These are per-target exceedance classifications on autocorrelated observations, not detection scores for independent flood episodes or calibrated probabilities. The selected 1 h persistence model ties its test baseline by definition, while other candidates score better on test; test results were not used to change the model choice. At 12 h, XGBoost has marginally lower test MAE than the validation-selected LSTM (0.06190 versus 0.06212 m). At 3, 6, and 24 h, selected models beat persistence on this holdout. The smoothness of stage and lack of usable rainfall inputs limit what these scores demonstrate. Full candidate results and predictions are in `reports/model_results/metrics.csv` and `test_predictions.csv`; no uncertainty intervals are available. The CWC API series is sparsely observed, so the results apply to exact target times where both the origin and future stage were recorded.

## 13. Limitations and future work

- Only 55.97% of hours are observed in the 2021–2025 stage window; missing intervals constrain both inference and representativeness.
- The API leaves `dataValidatedValue` empty, does not state timezone or independent gauge-zero metadata, and does not include a datatype-code dictionary in the response.
- Rainfall was excluded: the co-located CWC values are empty, and nearby WRD values require unit/sentinel review.
- Current LSTM inference is withheld when the latest observation lacks a complete preceding 24-hour feature window; a stale forecast is never returned.
- CWC and Assam WRD danger thresholds differ by 0.50 m; the current CWC HFL also differs by 0.10 m from the 2024 appraisal.
- The chronological holdout is one gauge and period; high R² and low errors do not establish generalization to other stations, flood peaks, or future regimes.
- No uncertainty intervals, calibrated event probabilities, inundation extent, impacts, or official warning outputs are produced.
- Single-station stage forecasting does not estimate floodplain inundation, exposure, impacts, or official warnings.
- After data acquisition, future work includes upstream rainfall weighting, upstream stage/discharge, probabilistic intervals with calibration, additional stations, and independent event validation.

## 14. Conclusion

RiverGuard now retrieves and processes CWC Neamatighat HHS observations and produces leakage-conscious stage-only comparisons at five forecast leads. In a shared-origin comparison that includes a stage-change LSTM, validation selected XGBoost at 3 and 6 h and LSTM at 12 and 24 h, with persistence selected at 1 h. The selected models beat persistence at 3–24 h on the held-out sample and tie it at 1 h; results still reflect one sparse gauge, unavailable rainfall, and unresolved clock, datum, and threshold conflicts. Provider confirmation and independent event validation are needed before any operational use.

## 15. Literature review

Recent hydrological machine-learning studies show why forecast horizon, target variable, and validation design must be reported together. Siddiquee et al. (2026) [6] compare several models on daily discharge at Bahadurabad on the Brahmaputra using 30 antecedent days for direct 1–30 day forecasts. They preserve missing days, consolidate duplicate dates, use rolling-origin folds and a separate 2021–2023 test period, and quantify uncertainty. Model rankings vary across horizons and all tested methods underestimate the highest-flow decile. This is a useful basin-relevant precedent for leakage-resistant evaluation and flow-regime analysis, but it is daily discharge at a Bangladesh gauge, not hourly stage at Neamatighat; its scores cannot be transferred to RiverGuard.

Nayak et al. (2026) [7] study hourly stage forecasting in India's Baitarani basin at 1–24 hour leads, comparing LSTM, CNN, and Temporal Fusion Transformer models. Their publisher abstract reports the strongest 24-hour validation results for TFT (MAE 0.312 m; RMSE 0.446 m) and explicitly cautions that generalization may be constrained by data resolution and regional hydrology. It is a closer target-variable and horizon analogue than daily discharge research, but a different basin and station network. The results motivate horizon-specific comparisons; they do not establish which model will perform best in Assam.

Ashok and Pekkat (2026) [8] examine flood forecasting for urban Guwahati using hourly IMDAA meteorology, a dual-attention LSTM rainfall forecast, and a HEC-RAS Rain-on-Grid model, with inundation checked against Sentinel-1 flood mapping. This work is geographically relevant and illustrates a complete rainfall-to-inundation chain. Its target is pluvial urban rainfall and surface inundation, whereas this project currently targets river-gauge stage. That distinction matters: a river-stage model alone cannot claim to forecast urban flood extent. The paper also identifies constrained access to dense, high-resolution rain-gauge observations as a practical regional challenge.

Together, these studies support three design choices for RiverGuard: (1) treat stage and discharge as distinct prediction targets; (2) report performance separately by lead time and high-water regime, with chronological holdout and uncertainty analysis; and (3) keep gauge-level threshold comparison separate from spatial inundation modeling. The CWC FFS Neamatighat series enables a one-gauge stage experiment, while sparse coverage, absent rainfall, and undocumented datum/clock semantics constrain interpretation and transfer.

## References

1. Central Water Commission. *Appraisal of Floods 2024*, Annex II. https://cwc.gov.in/sites/default/files/appraisal-report-2024-publicationcompressed.pdf
2. Government of Assam, Water Resources Department. *Flood Information System: river-wise danger levels and highest flood levels*. https://waterresources.assam.gov.in/portlets/flood-information-system
3. National Water Informatics Centre. *National Water Data Portal datasets: Assam stage, Assam rainfall, CWC rainfall, and CWC discharge*. See direct links in [dataset_report.md](dataset_report.md).
4. Copernicus Climate Change Service. *ERA5 hourly data on single levels from 1940 to present*. https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels?tab=overview
5. India Meteorological Department. *Official Data Access Portal and API Reference*. https://api.imd.gov.in/public/ and https://api.imd.gov.in/public/api_reference.html
6. Siddiquee, K. N.-e.-A., M. T. Sarker, M. Al Qwaid, N. Barua, K. S. Akter, S. Chowdhury, M. S. Hossen, and M. S. Islam. 2026. “Advanced machine learning techniques for daily streamflow forecasting: a case study of the Brahmaputra River.” *Scientific Reports*. https://doi.org/10.1038/s41598-026-69747-1
7. Nayak, P. C., A. Tyagi, K. Nath, and J. P. Patra. 2026. “Water Level Forecasting Using a Transformer-Based Deep Learning Algorithm for the Baitarani Basin in India.” *Journal of Hydrologic Engineering* 31(5). https://doi.org/10.1061/JHYEFF.HEENG-6690
8. Ashok, S. P., and S. Pekkat. 2026. “Application of Deep Learning and Rain-On-Grid Hydrodynamic Modeling for Catchment-Scale Flood Forecasting in Guwahati, India.” *Journal of Flood Risk Management* 19(2), e70186. https://doi.org/10.1111/jfr3.70186
9. Government of Assam, Water Resources Department. *Daily Flood Bulletin*, 27 September 2019. https://waterresources.assam.gov.in/sites/default/files/swf_utility_folder/departments/wr_webcomindia_org_oid_3/menu/information_and_services/27.09.19.pdf
10. Central Water Commission. *Flood Forecast System: station observations and active metadata APIs*. https://ffs.india-water.gov.in/ and https://ffs.india-water.gov.in/iam/api/new-entry-data/specification/
11. Central Water Commission. *Daily Flood Forecast Bulletin*, 20 June 2024. https://cwc.gov.in/sites/default/files/central-flood-control-room-daily-bulletins-report-2_4.pdf
