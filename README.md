# RiverGuard AI

**Machine learning based river water-level forecasting for flood prediction and early warning**  
Research prototype for Assam, India.

RiverGuard AI is structured as a reproducible hydrology workflow: government data provenance, station selection, preprocessing, exploratory analysis, leakage-safe forecasting, station-specific threshold comparison, and a Streamlit dashboard.

## Run the dashboard

The repository includes the forecast code, trained models, hourly model input, evaluation results, and academic report. The complete project ZIP supplied with the release also includes the original source extracts, intermediate data tables, and populated SQLite database.

Clone the repository or extract the complete ZIP. From the directory containing this README, activate a Python 3.12 virtual environment and run the following commands.

```shell
python -m pip install -r requirements-release.txt
python -m streamlit run dashboard/app.py
```

The included observation snapshot ends on 12 November 2026 at 13:00 on the source clock. Its latest reading supports the one-hour persistence forecast. The longer horizons require recent hourly readings that are missing at that origin. The replay below evaluates all five horizons at eligible historical times.

## Verify the release

```shell
python -m unittest discover -s tests -v
python -m src.verify_release
```

The replay checks the archived results and scores the frozen models on later observations in the local 2026 snapshot. [Read the accuracy review](reports/release_review.md) or [download the scores](reports/model_results/release_validation.csv). The academic report describes the original experiment. New training runs exclude validation and test forecasts issued at or before the previous fitting cutoff.

## Current research status

The Assam Water Resources Department NWDP stage files contain three local bridge gauges, not the Brahmaputra CWC target gauges. A separate CWC public Flood Forecast System API provides the Neamatighat station series: 114,138 source readings from 1978-12-30 through 2026-11-12. The 2021–2025 modeling window contains 24,520 observed hourly bins out of 43,824 calendar hours (55.95% coverage); gaps are preserved. A 20 June 2024 CWC bulletin independently matches the API stage at 14:00 (85.19 m). The source does not expose a timezone or separate gauge-zero metadata, so timestamps remain on the naive CWC clock and datum semantics remain documented limitations.

Stage-only models were trained for exact 1, 3, 6, 12, and 24 hour targets using chronological 70/15/15 train, validation, and test partitions. With TensorFlow available, all candidates share forecast origins that have a complete 24-hour feature sequence. Validation selected Persistence for 1 h, XGBoost for 3 and 6 h, and LSTM for 12 and 24 h. Their held-out MAEs are 0.0082, 0.0157, 0.0298, 0.0621, and 0.1268 m. The selected models beat persistence at 3–24 h on this holdout; validation selection is retained even when a different candidate scores better on test data. Rainfall was excluded because the closest CWC gauge has 24,274 rows but zero numeric values. These are research results for one sparsely observed gauge, not an operational warning service. See [reports/dataset_report.md](reports/dataset_report.md) and [reports/academic_report_draft.md](reports/academic_report_draft.md) for the data caveats and full metrics.

On this holdout, selected-model F1 for target-time exceedance of the CWC warning threshold ranges from 0.995 (1 h) to 0.911 (24 h); danger-threshold F1 ranges from 0.985 to 0.730. These are pointwise threshold classifications on autocorrelated test samples, not event-episode detection scores or flood probabilities.

## Project structure

```text
riverguard-ai/
├── data/
│   ├── raw/                 # original NWDP CSVs; do not modify
│   ├── processed/           # hourly tables and later model input
│   ├── external/            # provider-issued additional files
│   └── metadata/            # hashes, source audit, station thresholds
├── dashboard/app.py         # Streamlit interface
├── models/                  # saved model artifacts after a verified run
├── notebooks/               # reproducible exploration notebook
├── reports/
│   ├── figures/
│   ├── model_results/
│   └── dataset_report.md
├── src/                     # collection, processing, features, models, risk, DB
├── tests/                   # unit checks for risk, leakage, and preprocessing
├── config.yaml
├── requirements.txt
└── README.md
```

## Setup

Use Python 3.11 or 3.12. From this directory:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

TensorFlow is an optional dependency for the LSTM architecture. Install it separately from `requirements-optional.txt` if a supported local wheel is available. Linear Regression, Random Forest, and XGBoost dependencies are in the main requirements file.

## Run the project

The downloaded original CSVs are already in `data/raw`. To refresh missing public resources and create SHA-256 provenance:

```powershell
python -m src.data_collection
```

Refresh the CWC FFS Neamatighat stage extract, then process telemetry to hourly tables. The FFS downloader preserves source observations and omits unrelated API transport metadata. Duplicate readings at an exact timestamp are first reduced by median. Hourly stage uses the median, rainfall increments are summed after exact-timestamp deduplication, and discharge rates use the hourly mean. Empty hours remain empty and are never filled with zeros or interpolation.

```powershell
python -m src.cwc_ffs
python -m src.data_preprocessing
python -m src.data_discovery
python -m src.eda
```

Run unit checks:

```powershell
python -m unittest discover -s tests -v
```

Start the dashboard:

```powershell
python -m streamlit run dashboard/app.py
```

Train or refresh the direct-horizon model comparisons:

```powershell
python -m src.train_models
```

Populate or refresh the SQLite database with source provenance, the station inventory, processed Neamatighat observations, model runs, and held-out test forecasts/risk assessments:

```powershell
python -m src.database
```

The train gate reads `quality_control.level_series_verified` from `config.yaml`. It is enabled for CWC station 019-UBDDIB after matching the station metadata and cross-checking a CWC bulletin. Review the documented clock, datum, gap, rainfall, and threshold limitations before changing the station or source. The training code uses chronological 70/15/15 splits, compares against a persistence baseline, and keeps the final test portion out of tuning. TensorFlow is optional; when installed, the LSTM is compared on the same complete 24-hour origins as the other candidates and predicts stage change from the observed origin level. The dashboard can generate forecasts from saved artifacts while external portals are unavailable; new point forecasts and threshold assessments are also upserted in SQLite.

## Bring in a verified stage series

Use the authorized government data import workflow in [data/external/README.md](data/external/README.md) for an alternate provider-issued stage series. The source file is copied unchanged and the normalized data are written to `data/processed/model_input.csv`. The expected model input has `station`, `timestamp`, and `level_m`; an optional provider-supplied `rainfall_mm` column is accepted only when its gauge and clock have been validated. Metadata must identify the agency, source URL, timezone, and units.

A fill-in [official data request draft](data/external/official_data_request_draft.md) is available if CWC confirmation of the API clock/datum semantics or redistribution permission is needed. It requires student/institution details and supervisor review before submission; the project has not sent a request.

## Scientific safeguards

- Never fill absent rainfall/stage hours with zero unless the provider confirms that convention.
- Do not supply future observed rainfall to a forecast.
- Keep source timestamps unlocalized until the provider confirms the timezone.
- Review gauge/datum changes and extreme values before training; do not silently drop flood peaks.
- Compare all models on the same chronological test periods. Choose on validation data only.
- Compute risk only for an exact station with a reviewed threshold. Threshold crossings are not official warnings or guaranteed flood events.
- Dashboard forecast times are relative to the latest stored CWC source-clock observation; the API does not label its timezone. Refresh the feed before interpreting a forecast against current local time.
- Water-level forecasting does not predict inundation extent, loss, or evacuation need.
- The dashboard is a student research prototype, not an operational warning service.

## Academic reporting

`reports/academic_report_draft.md` provides a BTP report draft, a short review of recent Brahmaputra, Indian stage-forecasting, and Guwahati flood-modeling studies, and source references. Published findings, source discovery, and RiverGuard experiments are kept separate. The results section reports the current chronological holdout and documents the limits of its one-gauge, stage-only experiment.
