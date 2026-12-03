# CHAPTER 1: INTRODUCTION

## 1.1 Background

River floods arise when flow in a channel or its connected floodplain exceeds the capacity of the channel and associated drainage paths. The water level at a gauge is a useful, locally observed state variable: it reflects the combined effects of upstream runoff, channel geometry, storage, tributary inflows, and recent weather. A forecast of future gauge level can therefore extend the time available to interpret a rising river and prepare resources. Gauge-level prediction remains only one part of flood risk analysis. Exposure, local drainage, embankments, terrain, and inundation depth determine impacts, and these variables are outside the present model.

Flooding is a recurring hydrological hazard in Assam. The Brahmaputra and its tributaries drain a large, topographically diverse basin into a broad alluvial valley. Monsoon rainfall over the basin, rapid runoff from steep headwaters, tributary contributions, sediment movement, and channel migration shape the timing and extent of floods. Floodplain communities also depend on fertile riverine land and are exposed to repeated inundation and erosion. Regional studies describe the coupled social and hydrological setting of the Assam floodplain and its livelihood implications (Borah et al., 2022). The 2024 Assam flood memorandum recorded impacts across 35 districts, including 4,295,611 people affected during the stated reporting period (ASDMA, 2024).

### 1.1.1 Gauge level as a forecasting target

A stage gauge reports water elevation relative to a local reference. The value is meaningful for comparisons at the same gauge when observations and thresholds share a datum. It does not directly measure discharge, floodplain depth, or the extent of inundation. RiverGuard therefore predicts the CWC stage series for the same Neamatighat station and compares those predictions with the station thresholds. Interpretations in this report retain the source clock and datum limitations documented by the provider feed.

## 1.2 Flooding scenario in Assam

The Brahmaputra system receives water from a broad Himalayan and Indo-Burman catchment, then flows through Assam's valley alongside tributaries and floodplain channels. Seasonal monsoon rainfall raises basin inflows, while local rainfall, tributary timing, and channel conditions influence how quickly stage changes at individual stations. The result is a spatially variable sequence of flood waves rather than a single state-wide level. The Assam floodplain is also shaped by erosion and sediment deposition; a gauge forecast at one point cannot resolve those processes across the valley (Borah et al., 2022).

Government records provide a station-specific way to describe warning thresholds and observed high-water levels. CWC's 2024 flood appraisal lists Neamatighat on the Brahmaputra, records a danger level of 85.54 m, and reports a new HFL of 87.47 m on 1 July 2024 at 02:00 (CWC, 2024a). Assam WRD publishes a separate Neamatighat danger value of 85.04 m (Assam WRD, 2026). The threshold discrepancy is material for interpretation and is surfaced in RiverGuard rather than silently reconciled.

## 1.3 Problem statement

Current observations describe the latest available gauge state. Preparedness decisions often need an estimate of how that state may evolve over a future period. The engineering problem addressed here is to construct an auditable pipeline that forecasts the future water level at Neamatighat using only observations available at forecast origin, evaluates that forecast on a later chronological period, and compares its predicted stage with a source-identified gauge threshold.

The available input has important constraints. The public CWC FFS stage series has long historical coverage, but observed hourly coverage in the selected 2021–2025 modelling window is 55.97%. Nearby rainfall candidates could not be verified as usable model input: the nearest CWC rainfall extract contains rows but no numeric measurements, and a nearby Assam WRD series failed the project's quality review. No matched Assam discharge series was available for this station. This report therefore evaluates stage-only forecasts and states the boundary of the resulting evidence.

## 1.4 Motivation

Machine learning can estimate nonlinear relationships between recent stage history, temporal features, and a future stage target without requiring a full hydraulic model. Tree ensembles can represent nonlinear interactions in tabular features, while recurrent models can process ordered sequences. These methods are useful comparators when their inputs are traceable and their evaluation preserves time order.

The project is motivated by the need to test such methods against a simple persistence forecast. River stage is strongly autocorrelated over short periods, so a sophisticated model must show value beyond carrying the latest observation forward. The evaluation also separates model selection from final testing, reports scores by forecast horizon, and describes the limited high-water evidence.

## 1.5 Aim and objectives

The aim is to develop and document a reproducible, single-station river stage forecasting prototype for Neamatighat on the Brahmaputra.

The completed objectives are:

1. Inspect government telemetry and station resources, preserve source provenance, and select a station with a long, identifiable stage history.
2. Process CWC FFS stage observations into hourly bins while retaining gaps and documenting duplicate handling.
3. Examine seasonal variation, missingness, extreme observed levels, and candidate rainfall and discharge records.
4. Construct stage history and calendar features and exact future targets at 1, 3, 6, 12, and 24 hours.
5. Compare persistence, linear regression, random forest, XGBoost, and LSTM models with chronological train, validation, and test samples.
6. Evaluate numerical errors and station-threshold exceedance classifications on a held-out test interval.
7. Integrate source status, historical observations, forecasts, threshold comparisons, and model results into the RiverGuard Streamlit dashboard.

## 1.6 Scope of work

The spatial scope is one CWC gauge: Neamatighat, station 019-UBDDIB, in Jorhat district, Assam. The stage record spans 30 December 1978 to 12 November 2026 in the refreshed raw extract. Model experiments use observations from 1 January 2021 through 31 December 2025. Forecasts target exact recorded stages at five direct lead times.

The model input is the CWC FFS stage series plus deterministic time features. No rainfall or discharge values enter the reported model run. The system uses Python for collection, processing, model comparison, risk calculations, and SQLite persistence, with Streamlit and Plotly for the interface. The report evaluates a research prototype; it does not claim calibrated flood probability, flood extent, official warning status, or operational service readiness.

## 1.7 Organization of the report

Chapter 2 reviews forecasting approaches and relevant river-stage and rainfall-runoff research. Chapter 3 describes the study location, sources, and records. Chapter 4 explains data cleaning, missingness, exploratory analysis, and features. Chapter 5 formalizes the models, training procedure, horizons, metrics, and leakage controls. Chapter 6 reports the measured results. Chapter 7 explains station threshold comparisons and warning logic. Chapter 8 documents the software and dashboard. Chapter 9 summarizes findings, contributions, limitations, and future work. Appendices provide source, model, and implementation details.

# CHAPTER 2: LITERATURE REVIEW

## 2.1 Traditional hydrological flood forecasting

Operational flood forecasting combines observations and modelled basin response. Rainfall-runoff models translate precipitation and catchment state into runoff; routing and hydraulic models then estimate flow or stage at forecast locations. CWC's appraisal describes a national advisory forecast system that combines hydrological and hydrodynamic modelling and uses rainfall products and forecast forcing to extend lead time (CWC, 2024a). Such systems represent basin and channel processes more explicitly than a single-gauge statistical model, but require calibrated catchment data, boundary conditions, and continuing operational maintenance.

Gauge-to-gauge correlation and unit-hydrograph methods remain useful for short-range response where data are limited and upstream observations provide a travel-time signal. Their usefulness depends on stable relationships between paired sites, reliable clocks, and sufficient flood-event coverage. A single downstream stage history can support a local persistence or machine-learning comparison, but it cannot substitute for a basin model that represents rainfall-runoff and channel routing.

## 2.2 Statistical time-series forecasting

Statistical forecasting represents the target as a function of its past values and, where available, external variables. Persistence is a transparent benchmark: it predicts that the stage at a future lead equals the most recent observed stage. For slowly varying series, this simple rule can achieve low short-lead error and provides a meaningful standard for more complex models.

Autoregressive and moving-average methods can represent linear dependence and seasonal patterns. Linear regression on engineered lag features similarly estimates a weighted combination of past levels and calendar indicators. These methods are interpretable and computationally inexpensive, but their fitted relationships can miss nonlinear stage responses, threshold behavior, and interactions among temporal features. Their performance must be measured on chronological samples because random shuffling would mix later hydrological states into training.

## 2.3 Machine learning in hydrological prediction

Supervised machine learning maps features available at a forecast origin to a future hydrological target. In hydrology, the quality and temporal alignment of inputs often govern predictive value as strongly as model choice. Rainfall, upstream stage, soil wetness, and discharge can add physical context, but only when station identity, units, timestamp semantics, missing values, and operational availability are established.

The present work uses a narrow one-gauge design and tests the value of lagged stage and calendar features. The results should be read as a local benchmark experiment. The project does not infer transferability to other stations, river regimes, or unobserved floodplain locations from a single held-out interval.

## 2.4 Random forest for water-level prediction

Random forests aggregate predictions from decision trees fitted to resampled data and randomized feature subsets. For regression, the forest averages tree outputs. This ensemble reduces the variance of a single deep tree and can model nonlinear interactions without scaling continuous features to a common range (Breiman, 2001).

A forest is appropriate for comparison on tabular lag and rolling features, though its predictions are piecewise constant over feature regions and cannot extrapolate trends in the same way as a parametric model. Feature importance summarizes how a fitted forest used candidate predictors; it does not establish hydrological causation. In the project, Random Forest is a candidate at every lead and remains unselected by validation for all five horizons.

## 2.5 XGBoost for hydrological forecasting

Gradient boosting constructs an additive ensemble of trees, where each new tree improves the current residual fit under a regularized objective. XGBoost introduced an efficient, scalable tree-boosting system with sparsity-aware processing and approximate split finding (Chen & Guestrin, 2016). The XGBoost regression implementation is included in the project as a tabular model candidate; its API exposes parameters such as tree count, depth, and learning rate (XGBoost Developers, 2026).

XGBoost can represent nonlinear interactions among stage lags, rolling statistics, and calendar predictors. It still depends on historical feature quality and cannot provide future rainfall information unless a verified forecast forcing is supplied. The project evaluates two small XGBoost configurations by validation MAE. The validation-selected XGBoost models are used for 3-hour and 6-hour stage forecasts.

## 2.6 LSTM networks for time-series forecasting

Long Short-Term Memory networks are recurrent neural networks designed to preserve useful information across sequence steps using gated cell updates. The original formulation addresses the difficulty of learning long temporal dependencies with ordinary recurrent backpropagation (Hochreiter & Schmidhuber, 1997). Current Keras documentation describes the LSTM layer as accepting a three-dimensional batch-by-timestep-by-feature input tensor (Keras, 2026).

Hydrological LSTM research has shown the value of sequence models for rainfall-runoff prediction when long input histories and hydrometeorological drivers are available (Kratzert et al., 2018). The RiverGuard LSTM receives a 24-hour sequence of complete feature rows, predicts stage change relative to the origin level, and restores that delta to an absolute level for scoring. In the current feature set, the sequence contains stage history and temporal encodings; rainfall fields are absent because the nearby candidate records were unusable.

The compact architecture is an LSTM layer with 16 units, dropout of 0.1, a dense layer with 8 ReLU units, and a one-value linear output. Training uses Adam with a learning rate of 0.001 and mean absolute error loss. Early stopping monitors validation loss, restores the best weights, and is capped at 12 epochs. The report does not attribute feature importance to this neural network because the model does not produce the same tree-based importance measure.

## 2.7 Rainfall-runoff relationships

Rainfall-runoff models connect meteorological forcing to basin response. LSTM rainfall-runoff studies learn these relationships from precipitation and historical discharge over catchments (Kratzert et al., 2018). Their input-output structure differs from RiverGuard's present stage-to-stage forecast. Forecasts at longer leads are more informative when they can use upstream rainfall or an upstream discharge/stage signal that is available at forecast time.

The CWC rainfall station closest to Neamatighat has 24,274 source rows in the inspected extract but no numeric observations. Missing rainfall is not interpreted as zero rain, and the project excludes it from feature construction and modelling. A nearby Assam WRD rainfall candidate also failed the quality review, while the project's inspected CWC discharge resources did not match the Neamatighat mainstem gauge. Consequently, rainfall-runoff behavior cannot be estimated or claimed from this experiment.

## 2.8 Multi-horizon water-level forecasting

Forecast difficulty generally increases with lead time because uncertainty in future forcing and river dynamics accumulates. Multi-horizon studies therefore report metrics separately at each lead. Gauch et al. (2021) studied single-network rainfall-runoff prediction at multiple temporal resolutions and discussed the challenges of combining short and long timescales. Nayak et al. (2026) compared LSTM, CNN, and Temporal Fusion Transformer models for hourly stage prediction in India's Baitarani basin at leads from 1 to 24 hours. Their publisher abstract reports validation MAE 0.312 m and RMSE 0.446 m for the 24-hour TFT forecast and cautions that generalization may depend on data resolution and regional hydrology.

Siddiquee et al. (2026) studied daily streamflow forecasting at Bahadurabad on the Brahmaputra using multi-horizon models, chronological validation, and uncertainty analysis. Their study is basin-relevant but uses daily discharge in Bangladesh rather than hourly stage at Neamatighat. Its reported skill cannot be transferred to this project. Together, these studies motivate lead-specific model selection and careful comparison of the target variable, time resolution, and validation design.

## 2.9 Existing flood early-warning systems

Government flood systems integrate station observations, rainfall estimates or forecasts, basin response models, and institutional dissemination procedures. CWC publishes station observations and flood products through its Flood Forecast System and describes additional advisory forecasting in its appraisal reports (CWC, 2024a; CWC, 2026). Assam WRD publishes gauge thresholds and daily flood bulletins, including station level, trend, and rainfall fields (Assam WRD, 2019; Assam WRD, 2026). Shejule and Pekkat (2026) combine short-term rainfall forecasting with a rain-on-grid hydrodynamic model for urban Guwahati, an inundation-focused system whose target differs from RiverGuard's gauge stage.

RiverGuard provides a student research interface for a local gauge record. It displays the current source snapshot, station thresholds, model results, and potential predicted crossings. Its threshold labels are calculated from project forecasts and station-specific reference values. They are not issued by CWC or Assam WRD and do not carry the authority of a government warning.

## 2.10 Research gaps

The project addresses a practical gap between a public station data feed and reproducible local model evaluation. Its source investigation showed that a regional telemetry catalog alone did not provide the candidate Brahmaputra stage series, so the public CWC FFS API was inspected and cross-checked against a CWC bulletin. The current data still leave timezone and independent gauge-zero metadata undocumented, and measured hourly coverage in the modelling window is incomplete.

The local rainfall input gap prevents multivariate rainfall-runoff comparison. Only one gauge is modelled, and the validation/test period cannot establish transferability or operational warning skill. Threshold exceedance metrics are computed at individual test targets; they do not count independent flood events. These limitations define the research gap that a later multi-station, forcing-aware, event-based, probabilistic study should address.

## 2.11 Scope of the present work

This report contributes a documented data audit, a one-gauge stage dataset, leakage-conscious direct-horizon comparisons, station-threshold evaluation, and an interactive dashboard. It does not develop a new hydrological theory or an operational flood warning procedure. The experimental claim is restricted to held-out point-forecast performance for exact observed target times in the selected 2021–2025 series.

# CHAPTER 3: STUDY AREA AND DATA DESCRIPTION

## 3.1 Introduction

This chapter describes the selected Neamatighat gauge, the data sources reviewed, the stage observations used in training, and the reasons rainfall and discharge are not model inputs. Source records and metadata are preserved under the project data directory, with audits and download manifests alongside the raw files.

## 3.2 Study area: Assam and Brahmaputra River Basin

The study site lies on the Brahmaputra mainstem in Assam, a region with recurrent monsoon flooding and a broad inhabited floodplain. The basin's large upstream catchment and tributary network result in stage changes that are influenced by conditions beyond the immediate gauge reach. Regional flood impacts include damage to housing, agriculture, transport, and livelihoods; ASDMA's 2024 memorandum records the scale of affected districts and communities (ASDMA, 2024). The present study uses this context to motivate forecasting and does not treat a station plot as a map of flood extent.

## 3.3 Selected river monitoring station

The selected station is Neamatighat, station code 019-UBDDIB, on the Brahmaputra in Jorhat district. CWC FFS station metadata gives the location as approximately 26.8606° N, 94.2517° E. The station was selected because the public API provides a long stage series and station-specific threshold metadata. A CWC bulletin value at Neamatighat provides an independent check on one timestamp and stage value. The source does not provide a documented timezone or independent gauge-zero history in the inspected record; the project preserves the provider clock and treats the active same-station thresholds as the comparison reference.

[[FIG:station_locator.png|Neamatighat gauge locator using the reported CWC coordinates. The axes show only a coordinate frame; no channel course, boundary, or satellite base layer is inferred.]]

## 3.4 Data sources

The source audit inspected CWC FFS, National Water Data Portal / NWIC telemetry, Assam WRD, and official meteorological data access routes. The CWC FFS API supplies the stage values used in model fitting. The CWC station table supplies active warning and danger levels used in risk comparison. The CWC appraisal and daily bulletin provide cross-check context. NWIC Assam stage, rainfall, CWC rainfall, and discharge resources were inspected for station match and usable records. The closest CWC rainfall extract had zero numeric measurements; the inspected CWC discharge files did not contain a matched Neamatighat mainstem station. IMD data access routes were reviewed, but no IMD historical rainfall series was downloaded or used (NWIC, n.d.; IMD, n.d.).

[[TABLE: Data sources and their role in the present study]]
| Agency or source | Record or product | Use in this report | Decision |
|---|---|---|---|
| CWC FFS API | Neamatighat HHS observations | Model target and historical analysis | Used; raw extract retained |
| CWC FFS station metadata | Coordinates and active station levels | Station identity and threshold comparison | Used; clock/datum caveats retained |
| CWC daily bulletin, 20 June 2024 | Neamatighat level at 14:00 | One source-value cross-check | Cross-check only |
| CWC flood appraisal 2024 | Danger level and new HFL | Official comparison context | Cited |
| Assam WRD Flood Information System | Neamatighat danger and HFL values | Threshold discrepancy review | Cited; not substituted for CWC FFS |
| NWIC telemetry catalog | Assam stage, Assam rainfall, CWC rainfall, CWC discharge | Station match and data-quality audit | Candidate resources reviewed; not model inputs |
| IMD data access portal | Historical and forecast product descriptions | Source-route review | No record downloaded or used |

## 3.5 River water-level dataset

The refreshed raw CWC FFS extract contains 114,138 source readings from 30 December 1978 through 12 November 2026. The station is identified as Neamatighat, code 019-UBDDIB, and the source datatype field is HHS. The downloaded API response has an empty validated-value field, so the project's numeric stage column uses the source dataValue field. No independent interpretation of the HHS abbreviation is added beyond the source field value.

The 20 June 2024 CWC daily bulletin lists 85.19 m at Neamatighat at 14:00; the API observation for that source timestamp has the same value (CWC, 2024b). This supports the station and value interpretation for that record. It does not resolve the full time-zone, datum, or validation semantics of the source series.

## 3.6 Rainfall dataset

Rainfall sources were examined to determine whether a local observed forcing could be aligned with stage. The nearest CWC rainfall candidate, named Nematighat, has 24,274 rows in the downloaded file but zero numeric rainfall values. The project does not fill these absent values with zero and does not calculate rainfall-stage lag correlations from empty measurements. A nearby Assam WRD rainfall candidate contained suspicious values that require provider unit and sentinel clarification. Rainfall is therefore excluded from the reported forecast features.

The project did not download an IMD station-hourly rainfall series or ERA5 rainfall for this model run. These are possible future data sources, subject to station matching, availability, and timestamp alignment. They are not described as project inputs.

## 3.7 Dataset integration and temporal alignment

The stage series is processed independently into hourly bins. Exact duplicate timestamps are reduced by the median before hourly aggregation; hourly stage uses the median of readings in that hour. Empty hours remain missing. Because no validated rainfall series was available, there is no rainfall-stage join in the final model table. Discharge files were inspected during source discovery but did not produce a matched Neamatighat input.

The project retains timestamps as naive source-clock values because the API does not label a timezone. Forecast origin and target are defined using those preserved timestamps. A target exists only when the exact timestamp at the requested lead has an observed stage. No interpolation creates target values.

## 3.8 Data description and statistical summary

The 2021–2025 modelling window contains 24,520 observed hourly stage bins out of 43,811 expected bins under the project's window calculation, corresponding to 55.97% coverage. The largest observed gap is 38 consecutive hours. Annual coverage ranges from 53.25% to 56.75%. These coverage figures characterize data availability and caution against interpreting model results as a continuously sampled record.

Across the processed 1978–2026 station series, the observed median is 84.36 m, the 90th percentile is 85.58 m, and the maximum is 87.47 m at 1 July 2024 02:00 on the preserved CWC clock. The June–September median is 84.845 m; the median in other months is 82.890 m. These are descriptive values in the source's metre field. The project applies no datum correction.

[[TABLE: Dataset summary and quality indicators]]
| Indicator | Observed value | Interpretation |
|---|---:|---|
| Raw CWC FFS stage readings | 114,138 | Refreshed Neamatighat HHS extract |
| Raw record period | 1978-12-30 to 2026-11-12 | Source timestamps, timezone unspecified |
| Processed hourly bins over full record | 108,009 | Observed bins; gaps remain absent |
| Modelling window | 2021-01-01 to 2025-12-31 | Stage-only experiment |
| Expected modelling-window bins | 43,811 | Project window calculation |
| Observed modelling-window bins | 24,520 | Hourly stage median available |
| Modelling-window coverage | 55.97% | Not gap-filled |
| Largest observed gap in modelling window | 38 h | No interpolation used |
| Nearby CWC rainfall rows / numeric values | 24,274 / 0 | Excluded from model |
| CWC danger level / HFL | 85.54 m / 87.47 m | Active threshold metadata and reported HFL |

## 3.9 Threshold source comparison

CWC FFS metadata lists a warning level of 84.54 m and danger level of 85.54 m, effective from 27 August 2020. Assam WRD lists Neamatighat danger at 85.04 m and HFL at 87.37 m. CWC's 2024 appraisal records the 2024 new HFL at 87.47 m and an existing HFL value of 87.37 m (CWC, 2024a; Assam WRD, 2026). RiverGuard uses the active CWC FFS warning and danger values for threshold calculations because the forecast series is from that CWC gauge. It separately records the Assam WRD values as a source discrepancy.

# CHAPTER 4: DATA PREPROCESSING AND FEATURE ENGINEERING

## 4.1 Introduction

The preprocessing pipeline standardizes columns and timestamps, records duplicate handling, aggregates observations to hourly frequency, and preserves missing periods. The feature pipeline builds predictors from values available at forecast origin and creates exact future stage targets for each horizon. No values from a future timestamp are used as an input feature.

## 4.2 Data cleaning

Raw downloaded files are preserved as source artifacts with metadata and checksums. Timestamps are parsed to a common datetime representation while retaining the source clock without a timezone. Numeric columns are converted explicitly. Exact duplicate timestamps are summarized by median for stage before hourly aggregation. The hourly stage value is the median of observations within each hour.

Missing hours are not interpolated, forward-filled, or converted to zero. Candidate extreme changes are retained for review rather than deleted solely because they are large. Across the full record, 91,394 exact adjacent-hour pairs are available for change analysis; the largest observed one-hour rise is 3.61 m and the largest fall is -3.69 m. The project reports these as source-review flags and does not suppress them from the training record.

## 4.3 Missing data analysis

Coverage is calculated against an expected hourly index, and gaps are measured as intervals between valid observations. For the 2021–2025 modelling window, 24,520 of 43,811 expected hourly bins are observed. The largest gap is 38 hours. Coverage varies from 53.25% to 56.75% by calendar year. Since target generation requires exact observed stages, a missing target timestamp removes that sample at the relevant forecast lead.

The rainfall candidate with the best proximity to the stage station contains no numeric values. Its row count is not evidence of rainfall coverage. The report therefore leaves rainfall statistics and rainfall-stage correlations unestimated. A value of zero would represent a physical no-rain observation, which is not supported by these empty records.

[[FIG:neamatighat_annual_hourly_coverage.png|Annual fraction of expected hourly Neamatighat observations in the 2021–2025 modelling window.]]

## 4.4 Temporal data alignment

The modelling index is hourly and built from the station record. Stage observations are assigned to hourly bins and reduced by median. Because the provider does not identify a timezone, timestamps remain on the CWC source clock. A CWC bulletin comparison validates one 2024 record but is not enough to infer timezone semantics for every observation.

Forecast features are taken from time t, and each target is the station level at the exact time t+h for h in {1, 3, 6, 12, 24} hours. If the target timestamp is absent, that origin-horizon pair is unavailable. Future observed stage values do not enter the predictor row; future rainfall inputs are also absent.

## 4.5 Exploratory data analysis

The processed series shows seasonal variation and repeated rises during the monsoon months. The June–September median is 84.845 m compared with 82.890 m outside that period. The full-series median is 84.36 m, and the 90th percentile is 85.58 m. The highest recorded source value is 87.47 m on 1 July 2024 at 02:00. The CWC appraisal identifies that same date and level as the new Neamatighat HFL (CWC, 2024a).

The stage history plot uses daily median and maximum summaries for readability and overlays the CWC warning, danger, and HFL reference lines. The annual-coverage plot exposes irregular monitoring rather than presenting the full period as complete. A rise/fall diagnostic uses only exact one-hour pairs. Rainfall-stage lag correlations are unavailable because the nearest CWC rainfall candidate has no numeric values.

[[FIG:neamatighat_stage_daily_history.png|Daily median and maximum summaries of observed Neamatighat stage, with CWC station reference levels.]]
[[FIG:neamatighat_monthly_stage_profile.png|Observed monthly stage profile for Neamatighat.]]
[[FIG:neamatighat_monsoon_stage_comparison.png|Comparison of June–September and other-month stage distributions.]]
[[FIG:neamatighat_hourly_rise_fall.png|One-hour stage changes calculated only for exact adjacent-hour observations.]]

## 4.6 Feature engineering

Feature construction is implemented in the project module and operates at the forecast origin. It creates stage lags at 0, 1, 3, 6, 12, and 24 hours; rolling mean, standard deviation, minimum, and maximum features over 6-, 12-, and 24-hour windows; and stage changes over 1 and 6 hours. Calendar predictors include hour, day of year, month, a June–September indicator, and cyclical sine and cosine encodings for hour and month.

Optional rainfall lag and rolling-sum features exist in the reusable pipeline when a verified rainfall column is supplied. They are not present in this experiment because no usable rainfall values were available. This distinction keeps the documented feature set aligned with the fitted model artifacts.

[[FIG:feature_engineering.png|Origin-time feature construction and exact target generation.]]

[[TABLE: Predictor families used in the reported model run]]
| Feature family | Project features | Availability rule |
|---|---|---|
| Stage lags | 0, 1, 3, 6, 12, 24 h | Observed at or before origin |
| Rolling stage | Mean, standard deviation, minimum, maximum over 6, 12, 24 h | Complete prior/current window |
| Stage changes | Difference over 1 h and 6 h | Uses observed stage at or before origin |
| Calendar | Hour, day of year, month, monsoon flag, cyclical hour/month | Known at forecast origin |
| Rainfall | Optional lags and sums in pipeline | Absent from the reported run |

## 4.7 Lag and rolling features

The lag features provide the current and selected antecedent stage values. Rolling summaries describe the recent level range and variability. Rolling windows require complete observations across their specified width; incomplete windows remain missing and do not silently use partial data. A sequence sample is eligible for the LSTM only when all feature rows in its 24-hour input window are complete.

## 4.8 Target variable construction

For each lead h, the regression target is the observed stage at the exact future timestamp:

[[EQ: y(t,h) = stage(t + h), where h ∈ {1, 3, 6, 12, 24} hours]]

The model predicts absolute stage except the LSTM training target, which is the target stage minus the observed origin stage. The LSTM output is restored to absolute stage before evaluation and inference. This reparameterization encourages the sequence model to represent a level change while retaining stage-unit scoring.

## 4.9 Dataset preparation for machine learning

Each horizon has its own eligible origin-target pairs because exact target observations differ by lead. Within a horizon, all candidate models use the same eligible origins. When TensorFlow LSTM training is enabled, the common sample set is restricted to origins that also have a complete 24-hour feature sequence; the other candidates use this same set so comparisons remain aligned.

Feature rows are sorted chronologically. The modelling code forms training, validation, and test masks by the target timestamp. Feature scaling for the LSTM is fitted on the training portion and then applied to validation and test data. Test observations remain outside model selection and hyperparameter choice.

# CHAPTER 5: MACHINE LEARNING METHODOLOGY

## 5.1 Introduction

The forecasting task is supervised time-series regression. Each sample includes a feature vector derived from station observations available at its origin and a target stage at a future exact lead. A separate direct model comparison is performed for each of the five lead times.

## 5.2 Problem formulation

Let x(t) denote the feature vector available at forecast time t and y(t+h) the observed Neamatighat stage h hours later. The model learns a mapping f_h such that the forecast is:

[[EQ: y_hat(t + h) = f_h(x(t)); h ∈ {1, 3, 6, 12, 24}]]

The persistence comparator sets y_hat(t+h) equal to the latest observed stage at t. The exact-origin and exact-target rule avoids interpolating labels into missing gaps.

## 5.3 Forecasting framework

The training pipeline constructs a feature matrix, aligns it with each horizon target, applies a chronological split, tunes candidates on validation MAE, and scores the selected validation model once on a later test period. The model selected for each lead is saved with station, horizon, feature, and artifact metadata. The dashboard loads the saved artifacts for on-demand inference and records generated results in SQLite.

[[FIG:model_workflow.png|RiverGuard model preparation, validation selection, held-out scoring, and forecast use.]]

## 5.4 Linear regression

Linear regression estimates coefficients that map predictors to a future stage. It offers a simple multivariate baseline beyond persistence and can show whether lag and calendar features provide a useful linear correction to the current level. Its linear form cannot represent all nonlinear interactions, so it is compared against tree ensembles and an LSTM.

## 5.5 Random forest regression

For a sample with predictors x, a random forest fits a collection of decision trees and averages their regression outputs:

[[EQ: y_hat(x) = (1 / B) sum from b = 1 to B of T_b(x)]]

Here B is the number of trees and T_b is the prediction from tree b. Randomization across samples and predictors helps reduce dependence among the individual trees (Breiman, 2001). The project tests two parameter settings: 200 trees with unlimited depth, minimum leaf size 2, and all features at each split; and 400 trees with maximum depth 20, minimum leaf size 4, and 80% of features considered at a split. A fixed random seed of 42 is used.

## 5.6 XGBoost regression

XGBoost adds regression trees sequentially to reduce an objective that combines fit error and regularization. In this project, two configurations are considered: 300 estimators, maximum depth 3, learning rate 0.05; and 500 estimators, maximum depth 4, learning rate 0.03. The implementation uses squared-error regression with the XGBoost scikit-learn API (Chen & Guestrin, 2016; XGBoost Developers, 2026). Validation MAE determines which configuration is retained within the relevant comparison.

[[FIG:xgboost_concept.png|Conceptual gradient-boosting sequence used to explain the XGBoost candidate.]]

## 5.7 LSTM neural network

The LSTM receives a sequence tensor with shape (samples, 24 time steps, features). The recurrent layer updates a cell and hidden representation at each hourly step. The forget, input, and output gates regulate the information retained from earlier steps, written from the current input, and exposed to the next layer.

The implemented architecture is:

[[FIG:lstm_architecture.png|Implemented LSTM sequence and dense-output architecture.]]

The output is a scalar forecast of stage change from the origin stage. Model training uses Adam, MAE loss, batch size 512, no shuffling, and validation early stopping with patience 3 and maximum 12 epochs. Model fitting restores the best observed validation weights. Hyperparameter selection by validation MAE also selects the epoch count retained for the final horizon fit. TensorFlow is an optional dependency in the repository; the documented completed run includes trained LSTM artifacts at 12 and 24 hours and LSTM candidates at all horizons.

## 5.8 Model training and hyperparameter selection

The candidate set includes persistence, linear regression, random forest, XGBoost, and LSTM. Small declared grids were used rather than an exhaustive search. The best validation configuration is selected separately for each lead. The final test split is scored after selection and is not used to revise the winning model.

The validation-selected models are persistence at 1 hour, XGBoost at 3 and 6 hours, and LSTM at 12 and 24 hours. Although a different candidate can achieve a lower score on a specific held-out metric, the validation selection is retained to avoid selecting a model using test information.

[[TABLE: Candidate methods and the role they play in the comparison]]
| Method | Input form | Role |
|---|---|---|
| Persistence | Latest stage | Primary benchmark |
| Linear regression | Origin-time tabular features | Linear feature baseline |
| Random forest | Origin-time tabular features | Bagged nonlinear tree candidate |
| XGBoost | Origin-time tabular features | Gradient-boosted tree candidate |
| LSTM | Complete 24-hour feature sequence | Recurrent sequence candidate |

[[TABLE: Model configurations recorded in the training implementation]]
| Candidate | Tested configuration or training settings |
|---|---|
| Persistence | Carry forward last observed stage |
| Random Forest | (200 trees, unlimited depth, leaf 2, max_features 1.0); (400 trees, depth 20, leaf 4, max_features 0.8); random_state 42 |
| XGBoost | (300 trees, depth 3, learning rate 0.05); (500 trees, depth 4, learning rate 0.03) |
| LSTM | 24-step input; 16 LSTM units; dropout 0.1; dense 8 ReLU; scalar output; Adam 0.001; MAE; batch 512; up to 12 epochs; validation patience 3 |
| Linear Regression | Scikit-learn linear regression with origin-time features |

## 5.9 Forecasting horizons

The direct forecast horizons are 1, 3, 6, 12, and 24 hours. A distinct set of eligible target times and a distinct validation-selected model are used at each lead. Direct models avoid recursive reuse of the previous model's prediction. Metrics and model comparisons are therefore reported separately by lead.

## 5.10 Model evaluation metrics

Let y_i denote an observed stage, y_hat_i its forecast, and n the number of valid test pairs. Mean absolute error reports the average absolute difference in metres:

[[EQ: MAE = (1 / n) sum from i = 1 to n of |y_i - y_hat_i|]]

Root mean squared error penalizes larger residuals more strongly:

[[EQ: RMSE = sqrt((1 / n) sum from i = 1 to n of (y_i - y_hat_i)^2)]]

The coefficient of determination compares squared prediction error with the variation around the observed mean:

[[EQ: R^2 = 1 - [sum (y_i - y_hat_i)^2] / [sum (y_i - mean(y))^2)]]

For threshold classifications, a predicted target and observed target are independently labeled as exceeding the specified level. Precision is TP/(TP+FP), recall is TP/(TP+FN), and F1 is the harmonic mean of precision and recall. These metrics describe pointwise target-time exceedance classification. Because hourly observations are temporally autocorrelated, these values are not event-based flood detection scores.

MAPE is excluded. The API does not document an independent gauge-zero datum; percent errors based on a stage elevation would change under a constant datum offset even if absolute errors in metres remained unchanged.

## 5.11 Chronological split and leakage prevention

Eligible samples are ordered by target timestamp. The earliest 70% are used for fitting, the next 15% for validation and model selection, and the final 15% for test. Horizon-specific cutoffs are recorded in the metrics file. No random shuffling is used in the sequence training. The LSTM scaler is fitted using only its training portion.

Each feature uses current or past observations. The target is an exact future observation and is stored in a separate target column. Optional rainfall features are shifted to prevent future observed rainfall from entering the origin vector; they are not used in the reported run. Candidate comparisons within each horizon use aligned origins and targets.

[[FIG:chronological_split.png|Chronological model evaluation design with validation-based selection and held-out testing.]]

## 5.12 Methodological limitations

The comparison uses one sparse station series, a finite 2021–2025 training window, and exact target availability. It has no calibrated prediction interval. Point scores on valid samples do not describe performance during unobserved gaps. The study evaluates regression and gauge-threshold classification, not a coupled hydrological-hydraulic system or an official operational forecast.

# CHAPTER 6: RESULTS AND DISCUSSION

## 6.1 Introduction

This chapter reports the completed project run using the CWC Neamatighat stage series and the model artifacts saved by the repository. All error values are in metres. The final chronological test set is used only for evaluation. The model selected per horizon comes from validation MAE.

## 6.2 Dataset statistics

The model input covers 2021–2025 and contains 24,520 observed hourly stage bins. For the five horizons, test sample sizes range from 3,137 to 3,154 exact origin-target pairs. Samples are not extrapolated across missing targets. The 24-hour LSTM and its candidate comparisons use origins with complete 24-hour feature windows.

## 6.3 Exploratory data analysis results

The station's long processed record has a median stage of 84.36 m and a 90th percentile of 85.58 m. The seasonal median is higher in June–September than in other months in this record. The observed 87.47 m maximum occurred on 1 July 2024 at 02:00 on the CWC clock, corresponding to the new HFL in CWC's 2024 appraisal (CWC, 2024a).

The raw stage history is irregular in the modelling period. Annual coverage remains near 53–57%, and the longest observed gap is 38 hours. This sparse coverage limits event representation and prevents continuous hour-by-hour assessment. The rainfall source audit returned no numeric data for the nearest CWC gauge, so this chapter reports no rainfall effect, correlation, or feature contribution.

## 6.4 Model performance comparison

Table 6.1 reports the validation-selected model and its test performance. At 1 hour, persistence is selected by validation and has the same result as the persistence baseline. At 3 and 6 hours, XGBoost is selected and has lower test MAE than persistence. At 12 hours, LSTM is selected by validation; XGBoost has a slightly lower test MAE, but that test result is not used to alter selection. At 24 hours, LSTM is selected and outperforms persistence on test MAE.

[[TABLE: Validation-selected model performance on the held-out chronological test set]]
| Lead | Selected model | Validation MAE (m) | Test n | Test MAE (m) | Test RMSE (m) | Test R² |
|---:|---|---:|---:|---:|---:|---:|
| 1 h | Persistence | 0.00606 | 3,154 | 0.00820 | 0.01848 | 0.99942 |
| 3 h | XGBoost | 0.01312 | 3,152 | 0.01570 | 0.03166 | 0.99829 |
| 6 h | XGBoost | 0.02546 | 3,149 | 0.02981 | 0.05915 | 0.99405 |
| 12 h | LSTM | 0.04972 | 3,145 | 0.06212 | 0.11704 | 0.97680 |
| 24 h | LSTM | 0.09974 | 3,137 | 0.12684 | 0.22765 | 0.91292 |

Table 6.2 lists test MAE for every candidate. The values show increasing error with horizon for the selected model. Linear regression and tree methods provide useful comparisons; their rankings vary by lead. At 12 hours, XGBoost's test MAE is 0.06190 m, slightly below the validation-selected LSTM's 0.06212 m. Model choice remains based on validation data.

[[TABLE: Test MAE (m) across all candidate models and forecast leads]]
| Lead | Persistence | Linear Regression | Random Forest | XGBoost | LSTM |
|---:|---:|---:|---:|---:|---:|
| 1 h | 0.00820 | 0.00759 | 0.00707 | 0.00797 | 0.00734 |
| 3 h | 0.02382 | 0.01619 | 0.01686 | 0.01570 | 0.01751 |
| 6 h | 0.04690 | 0.03076 | 0.03386 | 0.02981 | 0.03236 |
| 12 h | 0.09115 | 0.06350 | 0.07360 | 0.06190 | 0.06212 |
| 24 h | 0.17194 | 0.13674 | 0.17155 | 0.13387 | 0.12684 |

[[FIG:model_test_mae_by_horizon.png|Held-out MAE by forecast lead for the model comparison.]]

## 6.5 Actual-versus-predicted stage analysis

The held-out actual-versus-predicted plots show that the models follow the broad stage pattern at each lead. The test error increases with forecast horizon, consistent with the growing uncertainty associated with longer lead times. The plots are not evidence that the model resolves unobserved hours or reproduces all rapid flood waves. Test targets exist only at exact recorded times.

[[FIG:test_actual_vs_predicted_1h.png|Observed and predicted stage at the 1-hour test lead.]]
[[FIG:test_actual_vs_predicted_3h.png|Observed and predicted stage at the 3-hour test lead.]]
[[FIG:test_actual_vs_predicted_6h.png|Observed and predicted stage at the 6-hour test lead.]]
[[FIG:test_actual_vs_predicted_12h.png|Observed and predicted stage at the 12-hour test lead.]]
[[FIG:test_actual_vs_predicted_24h.png|Observed and predicted stage at the 24-hour test lead.]]

## 6.6 Multi-horizon results

Selected-model MAE rises from 0.00820 m at one hour to 0.12684 m at 24 hours. Selected-model RMSE rises from 0.01848 m to 0.22765 m. These values reflect a single CWC stage series, the specified test interval, and only exact observed target pairs. Persistence is a strong short-lead reference; the 1-hour selected model is persistence itself.

## 6.7 Feature importance analysis

The tree-based feature-importance output for the selected 3-hour and 6-hour XGBoost fits is dominated by recent stage features. For the 3-hour model, importance is concentrated in the 1-hour lag, current level, and recent 6-hour rolling maximum. These features summarize strong temporal persistence in stage. The 6-hour candidate shows a similar emphasis on recent level and short rolling-window descriptors.

Feature importance is a model-specific descriptive quantity. Correlated lag features can divide or share importance, and the values do not establish causal influence. LSTM importance is not reported using the same measure. No rainfall feature appears in the trained model.

[[FIG:xgb_feature_importance_3h.png|Top fitted XGBoost feature importances for the selected 3-hour model.]]
[[FIG:xgb_feature_importance_6h.png|Top fitted XGBoost feature importances for the selected 6-hour model.]]

## 6.8 High-water and threshold performance

High-water MAE is computed for test targets at or above the CWC warning level of 84.54 m. Danger-level MAE uses observed targets at or above 85.54 m. Each horizon has 131 danger-level targets. The selected forecasts have lower danger-level MAE at short leads and higher error at longer leads.

[[TABLE: Selected-model performance for warning and danger threshold targets]]
| Lead | High-water n / MAE (m) | Danger n / MAE (m) | Warning F1 | Danger precision | Danger recall | Danger F1 |
|---:|---:|---:|---:|---:|---:|---:|
| 1 h | 1,504 / 0.01112 | 131 / 0.0284 | 0.995 | 0.985 | 0.985 | 0.985 |
| 3 h | 1,502 / 0.01924 | 131 / 0.0587 | 0.988 | 0.985 | 0.977 | 0.981 |
| 6 h | 1,501 / 0.03864 | 131 / 0.1157 | 0.977 | 0.947 | 0.954 | 0.951 |
| 12 h | 1,505 / 0.08364 | 131 / 0.2381 | 0.950 | 0.870 | 0.870 | 0.870 |
| 24 h | 1,519 / 0.16927 | 131 / 0.5639 | 0.911 | 0.760 | 0.702 | 0.730 |

The threshold F1 scores classify each individual test target by whether it is above the corresponding threshold. Hourly samples are autocorrelated and a single flood episode can contribute many targets. These scores therefore do not estimate event detection, false alarm duration, warning lead-time reliability, or calibrated flood probability.

## 6.9 Error analysis

For each lead, the project saves residual plots and full held-out predictions. The error distribution becomes wider at longer leads. Strongly persistent stage behavior contributes to low short-horizon errors. Sparse observation creates a second limitation: the evaluation does not score hours without a verified target, and unusual rises or falls that occur inside gaps cannot be assessed.

[[FIG:test_residuals_1h.png|Residual distribution for the selected 1-hour model.]]
[[FIG:test_residuals_6h.png|Residual distribution for the selected 6-hour model.]]
[[FIG:test_residuals_12h.png|Residual distribution for the selected 12-hour model.]]
[[FIG:test_residuals_24h.png|Residual distribution for the selected 24-hour model.]]

The model comparison does not estimate confidence or prediction intervals. It also does not test transfer to another station or a future flood regime. These omissions are material when interpreting a point forecast near a threshold.

## 6.10 Discussion

The measured results demonstrate that lagged stage and temporal features can support useful point forecasts for this one gauge within the held-out period. XGBoost is selected at 3 and 6 hours; the LSTM is selected at 12 and 24 hours; persistence is retained at one hour. The selected model scores improve upon persistence at 3–24 hours, while the one-hour selected model equals the persistence baseline.

Hydrologically, the feature importances and the persistence benchmark both indicate that recent stage contains strong short-term information. The absence of valid rainfall and upstream discharge prevents attributing changes to basin forcing and limits forecast usefulness as lead time grows. Threshold classifications summarize whether a predicted point falls above a selected gauge level; they do not translate directly into inundation, impacts, or action recommendations.

# CHAPTER 7: FLOOD-RISK ASSESSMENT AND EARLY-WARNING SYSTEM

## 7.1 Introduction

RiverGuard converts stage observations or forecasts into a station-threshold category using reviewed Neamatighat levels. It also searches the forecast values in chronological order for the first predicted crossing. This logic creates a transparent interface for discussing gauge condition. It does not estimate probability or initiate official warning dissemination.

## 7.2 Official warning and danger levels

CWC FFS metadata provides warning at 84.54 m and danger at 85.54 m for Neamatighat, effective from 27 August 2020. Assam WRD lists danger at 85.04 m and HFL at 87.37 m. CWC's 2024 appraisal reports the new HFL at 87.47 m (CWC, 2024a; Assam WRD, 2026). RiverGuard uses the same-station CWC FFS warning and danger values for its configured comparisons and keeps the Assam WRD difference visible.

## 7.3 Flood-risk categorization

If a verified station threshold set is configured, current or predicted stage is categorized as:

[[TABLE: Deterministic stage categories used by the project]]
| Category | Rule for Neamatighat |
|---|---|
| NORMAL | Stage is below 84.54 m |
| WARNING | Stage is at least 84.54 m and below 85.54 m |
| DANGER | Stage is at least 85.54 m |
| UNCONFIGURED | Station threshold is unavailable or unverified |

The category describes gauge level relative to selected reference values. Local inundation can occur below or above a gauge threshold depending on channel, floodplain, embankment, rainfall, and drainage conditions.

## 7.4 Predicted-level comparison and threshold crossing

For each saved forecast, the dashboard compares the predicted stage with the configured warning and danger values. It calculates the difference between threshold and forecast level and sorts forecast times to find the first value at or above the selected threshold. If no forecast point crosses the threshold, no crossing time is displayed.

[[FIG:risk_workflow.png|Observed and predicted stage comparison with the configured gauge thresholds.]]

The forecast path tests the first-crossing logic on discrete forecast points. It does not interpolate a crossing time between forecast points, and it does not assign a flood probability. The time labels preserve the source clock because the CWC feed does not identify a timezone.

## 7.5 Early-warning logic

The prototype warning logic has four steps: check that the station and threshold source are verified; obtain a current observation or model output; compare the level with warning and danger values; and display a category, margin, or predicted crossing. If configuration or source identity is missing, the system returns an unconfigured state rather than assigning a risk category.

The dashboard displays that predictions use only observations available at the origin and that no uncertainty interval is calibrated. Current live inference also refuses horizons for which the latest complete LSTM input window is stale. Such checks help prevent use of old sequence inputs as a current forecast.

## 7.6 Limitations of threshold-based assessment

Gauge-level threshold exceedance is one indicator for a specific river station. The comparison does not map water depth across land, estimate people or assets exposed, account for levee failure, or model urban drainage. The CWC and Assam WRD values differ at Neamatighat, so the selected source must remain visible. A threshold crossing in a model output is a conditional point-forecast result and carries no government warning authority.

## 7.7 Practical applications

When used with provider-verified inputs and local review, a short-horizon stage dashboard could help students and analysts inspect observed trends, compare scenarios, and identify when a point forecast approaches a station threshold. The present prototype supports those research and demonstration purposes. Operational decisions require authoritative forecast procedures, uncertainty information, validated telemetry, and communication protocols beyond this project.

# CHAPTER 8: SYSTEM IMPLEMENTATION AND DASHBOARD

## 8.1 System architecture

RiverGuard is organized as Python modules for data acquisition and discovery, preprocessing, feature construction, training, inference, flood-risk comparison, and database persistence. The Streamlit interface reads the prepared data and model artifacts and presents historical stage, model results, source notes, and risk comparisons. The repository contains raw and processed datasets, reports, models, tests, and notebooks.

[[FIG:system_architecture.png|RiverGuard software and data flow as implemented in the repository.]]

## 8.2 Technology stack

The implementation uses Python, Pandas and NumPy for data operations, scikit-learn for baseline and tree models, XGBoost for boosted trees, and optional TensorFlow/Keras for the LSTM. Plotly renders interactive dashboard charts. Streamlit provides the interface, and SQLite stores station/source metadata, observations, model runs, held-out forecasts, and risk records. The active project configuration and dependency files are included in the repository.

## 8.3 Backend and data processing

The source modules separate CWC FFS retrieval, NWIC resource discovery, preprocessing, feature engineering, model training, evaluation, prediction, threshold risk, and database operations. Raw files remain separate from hourly processed data. Model outputs are saved under the reports/model_results directory, while trained model artifacts are stored under models.

Database inspection after the completed run showed 10 sources, 26 stations, 108,009 hourly stage observations, 25 model runs, and 78,688 forecast records, including 78,685 held-out forecasts and three live point outputs from a forecast-interface check. These are repository snapshot counts, not a measure of public service users or warning events.

## 8.4 Machine-learning integration

Each saved model artifact is associated with station, forecast horizon, model type, feature list, and training metadata. The dashboard can generate forecasts for supported horizons and store forecast and risk results. It provides held-out prediction plots and model metrics for reference. Live forecasts are tied to the latest available stored observation. The application warns that the provider clock timezone is unspecified and that prediction intervals have not been calibrated.

## 8.5 Database design

The SQLite schema includes source and station records, hourly observations, model-run records, held-out forecast results, and risk assessments. Station metadata includes the selected CWC warning, danger, and HFL values. Forecast records preserve the station, horizon, origin and target timestamp, predicted stage, source/model metadata, and threshold assessment.

[[FIG:database_flow.png|SQLite data entities and their relationships in the project workflow.]]

## 8.6 Streamlit dashboard

The dashboard presents six main views: Overview, Historical analysis, Forecasting, Flood risk, Station & sources, and Model performance. The Overview shows the selected river and station, latest observed stage, current threshold category, source-clock timestamp, forecast controls, and a note about uncalibrated intervals. Historical analysis provides date filtering and hourly or daily data downloads. Forecasting provides configured horizons and forecast plots. Flood risk compares current and predicted levels with thresholds. Station & sources shows station details and data provenance. Model performance displays held-out metrics, actual-versus-predicted plots, residual summaries, and feature importance.

The report includes screenshots captured from the running application. The screenshot state is a view of the existing dashboard and does not add or imply features beyond those in the project code.

[[FIG:dashboard_overview.png|RiverGuard AI dashboard overview showing the station status and forecast controls.]]
[[FIG:dashboard_model_performance.png|RiverGuard AI model performance view with held-out forecast comparison.]]

## 8.7 Historical and forecast visualization

Historical views use observed hourly stage and derived daily summaries. Forecast views display the lead, origin, target timestamps, and predicted values. Threshold overlays show the configured station source. All time labels preserve the CWC source clock, and the dashboard states that the API does not identify a timezone.

## 8.8 Dashboard testing and functionality

The existing project test suite completed with 29 passing tests; Python compile checks completed. Streamlit AppTest was exercised with default settings and both optional source-inspection datasets enabled without reported errors. The forecast controls generated 1-, 3-, and 6-hour outputs in the test session. The interface safely refused 12- and 24-hour live inference when the newest complete LSTM input window was older than the latest observation. These checks verify application behavior under the tested data state; they do not establish operational uptime or forecast reliability.

[[TABLE: Functional checks recorded for the dashboard and project]]
| Check | Observed outcome |
|---|---|
| Unit tests | 29 passed |
| Python compilation | Completed |
| Streamlit AppTest default state | No reported errors |
| Streamlit AppTest with optional source checks | No reported errors |
| Live 1 h, 3 h, 6 h forecast controls | Generated outputs during test |
| Live 12 h, 24 h controls with stale LSTM window | Refused safely |
| Source-clock timezone notice | Displayed |
| Prediction-interval notice | Displayed |

# CHAPTER 9: CONCLUSION AND FUTURE SCOPE

## 9.1 Summary of work

This project assembled an auditable stage forecasting workflow for CWC FFS station 019-UBDDIB at Neamatighat on the Brahmaputra. It preserved source files, checked station identity and a 2024 bulletin value, processed observed readings to hourly bins, documented missingness and source limitations, constructed lag and calendar features, trained five candidate methods across five direct leads, and connected the results to a Streamlit dashboard with station-threshold comparison.

## 9.2 Major findings

The raw CWC series contains 114,138 readings over 1978–2026. The 2021–2025 modelling window contains 24,520 observed hourly bins and 55.97% coverage. The nearest CWC rainfall candidate has no numeric values and was excluded. Validation selected persistence at 1 hour, XGBoost at 3 and 6 hours, and LSTM at 12 and 24 hours. Selected-model test MAE ranges from 0.00820 m at 1 hour to 0.12684 m at 24 hours. Selected models improve on persistence at 3–24 hours on the specified holdout; the 1-hour model ties persistence by design.

The results are point forecasts for one gauge and period. Danger-level target errors increase with lead, and the 24-hour danger-target MAE is 0.5639 m. Threshold F1 values are pointwise classifications on autocorrelated observations, not event detection or calibrated risk probabilities.

## 9.3 Contributions

The project contributes a traceable source audit that selected a usable CWC FFS stage feed, an explicit missing-data and timezone policy, aligned model comparisons by lead, an auditable set of actual performance artifacts, and an interactive system that surfaces source and threshold context alongside forecasts. The work also records why rainfall and discharge were not included in the reported models.

## 9.4 Limitations

The experiment is limited to a single gauge and a stage-only predictor. Hourly coverage is incomplete; the nearest rainfall feed has no numeric observations; the source timezone and independent gauge-zero metadata are undocumented; and CWC and Assam WRD danger values differ by 0.50 m. The project does not estimate confidence intervals, calibrated probabilities, event-based warning skill, flood extent, exposed population, or flood impacts. Forecast results only score timestamps with exact observations.

## 9.5 Future scope

Future work can seek provider confirmation of the HHS code, timezone, validation status, and datum history; obtain quality-controlled rainfall and upstream stage or discharge; and extend the model to a multi-station dataset. Additional studies should test independent flood seasons, use event-based verification, quantify forecast uncertainty, and couple stage forecasting with hydraulic or terrain-based inundation modeling. Any alert delivery or operational use would require an approved institutional workflow and independent validation.

## 9.6 Final conclusion

RiverGuard demonstrates a reproducible, station-specific stage forecasting prototype based on CWC FFS data. It provides measured held-out point forecasts at five lead times and a transparent threshold comparison interface. The evidence supports further research on verified inputs and independent events; it does not support treating the prototype as an official flood warning system.

# APPENDIX A: DATASET AND SOURCE DETAILS

## A.1 Source inventory

The source audit files include resource metadata, station inventory, missingness by station, retrieval manifest, thresholds, and CWC FFS station metadata. The refreshed stage file has SHA-256 009e03f73f7f2a6afb3519d3428068882d6cf7ef33a3767f27652778775c836a. The source timestamp of the latest record is 2026-11-12T13:00:00, and the retrieval time is 2026-11-12T13:07:41.800774+00:00 UTC.

[[TABLE: Principal project data files and their role]]
| File | Role |
|---|---|
| data/raw/cwc_ffs_neamatighat_hhs.csv | Preserved raw CWC FFS stage observations |
| data/metadata/cwc_ffs_neamatighat_metadata.json | Station identity and retrieval details |
| data/metadata/download_manifest.json | Source and checksum manifest |
| data/metadata/station_inventory.csv | Reviewed station inventory |
| data/metadata/missingness_station_report.csv | Station-level missingness audit |
| data/metadata/station_thresholds.json | Configured threshold values and source notes |
| data/processed/cwc_ffs_neamatighat_stage_hourly.csv | Hourly stage bins used for analysis |
| reports/model_results/metrics.csv | Model comparison and test metrics |
| reports/model_results/test_predictions.csv | Held-out predictions |

## A.2 Source and observation caveats

The CWC API validated-value field is empty. The source dataValue field is used for the numeric series. The API response does not identify a timezone or independent gauge-zero datum. The project does not use absent rainfall as zero, does not interpolate missing stage, and does not delete high changes from the record. The threshold metadata are treated as reference values for the same gauge while source conflicts remain documented.

# APPENDIX B: ADDITIONAL STATISTICAL ANALYSIS

## B.1 Descriptive statistics

The project records a full-period observed median of 84.36 m, a 90th percentile of 85.58 m, and a maximum of 87.47 m. June–September median is 84.845 m; other-month median is 82.890 m. Annual observation coverage in the modelling period ranges from 53.25% to 56.75%. The maximum observed inter-hour rise is 3.61 m and fall is -3.69 m among 91,394 exact adjacent-hour pairs. Extreme changes are retained and flagged for provider review rather than removed.

## B.2 Coverage interpretation

Coverage is the number of observed hourly bins divided by the expected hourly index used in the project's window calculation. It is not a measure of spatial representativeness or accuracy. The exact target rule further reduces sample counts by horizon when either the origin history or future target is missing.

# APPENDIX C: MODEL CONFIGURATION

## C.1 Hyperparameters and training settings

The configured candidate grids are summarized in Chapter 5. The final models selected by validation are persistence for 1 hour, XGBoost for 3 and 6 hours, and LSTM for 12 and 24 hours. Hyperparameter tuning uses validation MAE only. The held-out test interval remains excluded from model selection. Exact train and validation cutoffs by horizon are recorded in reports/model_results/metrics.csv.

## C.2 Output and reproducibility files

Training status is saved in reports/model_results/training_status.json. The selected model artifacts are models/neamatighat_1h_persistence.pkl, models/neamatighat_3h_xgboost.pkl, models/neamatighat_6h_xgboost.pkl, models/neamatighat_12h_lstm.keras, and models/neamatighat_24h_lstm.keras, with LSTM metadata pickles alongside the Keras files. Full candidate metrics, validation grid, feature importance, and test predictions are retained in reports/model_results.

# APPENDIX D: ADDITIONAL MODEL EVALUATION

## D.1 Held-out comparisons and residuals

The main body includes actual-versus-predicted plots at all five horizons and selected residual plots. The project output directory retains full test predictions and metric tables for additional review. These outputs are point comparisons on the eligible test samples.

# APPENDIX E: IMPLEMENTATION DETAILS

## E.1 Reproduction sequence

The repository README documents the commands to refresh CWC FFS observations, process telemetry, rebuild source audits and EDA, train model comparisons, populate SQLite, and launch the dashboard. Public source refreshes may change later files, so this report describes the snapshot retrieved on 12 November 2026.

## E.2 Inference safeguards

Forecast generation uses only observations available at origin. A complete feature sequence is required for LSTM inference. The application refuses 12- and 24-hour live forecasts if that LSTM input window is stale relative to the latest observation. Forecast origin and target labels remain on the CWC source clock, which has unspecified timezone.

# APPENDIX F: DASHBOARD SCREENSHOTS

## F.1 Overview

The overview image is a direct capture of the running RiverGuard dashboard, with the station, latest observation, risk status, forecast controls, and source-clock caveat visible.

## F.2 Model performance

The model-performance image is a direct capture of the running dashboard view for held-out model results. These screenshots document interface state only; they do not replace the saved model output tables.

# REFERENCES

Assam State Disaster Management Authority (ASDMA). (2024), “Assam Flood Memorandum 2024,” Government of Assam, https://asdma.assam.gov.in/sites/default/files/swf_utility_folder/departments/asdma_revenue_uneecopscloud_com_oid_70/menu/document/assam_flood_memorandum_2024_.pdf (Accessed: 12 November 2026).

Assam Water Resources Department (Assam WRD). (2019), “Daily Flood Bulletin, 27 September 2019,” Government of Assam, https://waterresources.assam.gov.in/sites/default/files/swf_utility_folder/departments/wr_webcomindia_org_oid_3/menu/information_and_services/27.09.19.pdf (Accessed: 12 November 2026).

Assam Water Resources Department (Assam WRD). (2026), “Flood Information System: River-wise Danger Levels and Highest Water Levels,” Government of Assam, https://waterresources.assam.gov.in/portlets/flood-information-system (Accessed: 12 November 2026).

Borah, L., B. Kalita, P. Boro, A. S. Kulnu, and N. Hazarika. (2022), “Climate Change Impacts on Socio-Hydrological Spaces of the Brahmaputra Floodplain in Assam, Northeast India: A Review,” Frontiers in Water, 4, 913840. https://doi.org/10.3389/frwa.2022.913840.

Breiman, L. (2001), “Random Forests,” Machine Learning, 45(1), 5–32. https://doi.org/10.1023/A:1010933404324.

Chen, T., and C. Guestrin. (2016), “XGBoost: A Scalable Tree Boosting System,” Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining, 785–794. https://doi.org/10.1145/2939672.2939785.

Central Water Commission (CWC). (2024a), “Appraisal of Floods 2024,” Government of India, https://cwc.gov.in/sites/default/files/appraisal-report-2024-publicationcompressed.pdf (Accessed: 12 November 2026).

Central Water Commission (CWC). (2024b), “Daily Flood Forecast Bulletin, 20 June 2024,” Government of India, https://cwc.gov.in/sites/default/files/central-flood-control-room-daily-bulletins-report-2_4.pdf (Accessed: 12 November 2026).

Central Water Commission (CWC). (2026), “Flood Forecast System: Station Observations and Metadata API,” Government of India, https://ffs.india-water.gov.in/iam/api/new-entry-data/specification/ (Accessed: 12 November 2026).

Gauch, M., F. Kratzert, D. Klotz, G. Nearing, J. Lin, and S. Hochreiter. (2021), “Rainfall–Runoff Prediction at Multiple Timescales with a Single Long Short-Term Memory Network,” Hydrology and Earth System Sciences, 25, 2045–2062. https://doi.org/10.5194/hess-25-2045-2021.

Hochreiter, S., and J. Schmidhuber. (1997), “Long Short-Term Memory,” Neural Computation, 9(8), 1735–1780. https://doi.org/10.1162/neco.1997.9.8.1735.

India Meteorological Department (IMD). (n.d.), “Official Data Access Portal and API Reference,” https://api.imd.gov.in/public/ and https://api.imd.gov.in/public/api_reference.html (Accessed: 12 November 2026).

Keras. (2026), “LSTM Layer API Documentation,” https://keras.io/api/layers/recurrent_layers/lstm/ (Accessed: 12 November 2026).

Kratzert, F., D. Klotz, C. Brenner, K. Schulz, and M. Herrnegger. (2018), “Rainfall–Runoff Modelling Using Long Short-Term Memory (LSTM) Networks,” Hydrology and Earth System Sciences, 22, 6005–6022. https://doi.org/10.5194/hess-22-6005-2018.

National Water Informatics Centre (NWIC). (n.d.), “National Water Data Portal Telemetry Datasets for Assam Stage, Assam Rainfall, CWC Rainfall, and CWC Discharge,” Government of India, https://nwdp.nwic.gov.in/en/dataset/river-water-level-telemetry-hourly-assam-department and https://www.nwdp.nwic.gov.in/dataset/rainfall-assam-telemetry-hourly (Accessed: 12 November 2026).

Nayak, P. C., A. Tyagi, K. Nath, and J. P. Patra. (2026), “Water Level Forecasting Using a Transformer-Based Deep Learning Algorithm for the Baitarani Basin in India,” Journal of Hydrologic Engineering, 31(5). https://doi.org/10.1061/JHYEFF.HEENG-6690.

Shejule, P., and S. Pekkat. (2026), “Application of Deep Learning and Rain-On-Grid Hydrodynamic Modeling for Catchment-Scale Flood Forecasting in Guwahati, India,” Journal of Flood Risk Management, 19(2), e70186. https://doi.org/10.1111/jfr3.70186.

Siddiquee, K. N.-e.-A., M. T. Sarker, M. Al Qwaid, N. Barua, K. S. Akter, S. Chowdhury, M. S. Hossen, and M. S. Islam. (2026), “Advanced Machine Learning Techniques for Daily Streamflow Forecasting: A Case Study of the Brahmaputra River,” Scientific Reports. https://doi.org/10.1038/s41598-026-69747-1.

XGBoost Developers. (2026), “Python API Reference: XGBRegressor,” https://xgboost.readthedocs.io/en/stable/python/python_api.html (Accessed: 12 November 2026).
