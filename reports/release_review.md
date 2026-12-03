# Forecast accuracy review

Reviewed on 2 December 2026. The bundled models forecast water level at the CWC Neamatighat gauge, in metres on its published gauge scale. The independent replay uses the local observation snapshot ending 12 November 2026. No new live observations were fetched.

## Frozen models on later observations

Forecast origins are in 2026, after the development period. Each comparison uses the same origin and observed target for the model and persistence baseline. The baseline carries the latest observed level forward. Each horizon has a different number of eligible observations because the target and required input history must be present.

| Lead | Model | Targets | Mean absolute error (cm) | Persistence (cm) | Largest absolute error (cm) |
|---:|---|---:|---:|---:|---:|
| 1 h | Persistence | 4,415 | 0.59 | 0.59 | 27.0 |
| 3 h | XGBoost | 4,388 | 1.43 | 1.76 | 33.8 |
| 6 h | XGBoost | 4,385 | 2.48 | 3.46 | 46.5 |
| 12 h | LSTM | 4,357 | 4.63 | 6.68 | 62.7 |
| 24 h | LSTM | 4,347 | 9.45 | 12.58 | 87.3 |

Each lead contained 100 target observations at or above 85.54 m. For those targets, 24-hour MAE was 28.87 cm. Consecutive high readings can belong to the same flood. The results describe hourly targets at this gauge. A prediction interval and event-level warning accuracy remain uncalibrated.

## Data used for fitting

The development period covers 2021 through 2025. Each sample pairs a forecast origin with an observed level at the exact target hour. The original comparison required complete 24-hour feature windows for every candidate, including the baseline. The counts below reproduce the original split from the observed timestamps, feature availability and archived cutoff dates. The final fitting stage for learned models combined the two earlier partitions. Persistence simply carries the latest reading forward.

| Lead | Initial training examples | Validation examples | Final fitting examples available | Held-out test examples |
|---:|---:|---:|---:|---:|
| 1 h | 14,722 | 3,155 | 17,877 | 3,154 |
| 3 h | 14,710 | 3,152 | 17,862 | 3,152 |
| 6 h | 14,696 | 3,149 | 17,845 | 3,149 |
| 12 h | 14,677 | 3,145 | 17,822 | 3,145 |
| 24 h | 14,642 | 3,138 | 17,780 | 3,137 |

The horizons reuse many of the same observations. Adding rows across horizons would overstate the amount of independent data.

## Reproduction and corrections

Reaggregating the raw CWC extract reproduced all 108,009 hourly water levels in the model input. The five development years contain 24,520 observed hours out of 43,824 calendar hours (55.95%). The November academic report used a shorter denominator of 43,811. This changes the stated coverage without changing the underlying observations.

The verification script matches timestamps and observed targets for all 25 saved candidate score rows, recomputes MAE, RMSE, and R-squared, and replays every archived prediction from the five winning artifacts within 0.00002 m. It also invokes the dashboard inference function on truncated history for one archived origin per horizon. The shipped weights come from the original run.

The original split used target time, so a few test forecasts had origins at or before the final fitting cutoff. The release CSV separately scores only original holdout forecasts issued strictly after that cutoff. Future training runs enforce the same rule at the validation and test boundaries. This can change scores or the selected model on retraining.

Missing or nonfinite levels now produce an unavailable threshold status. Tree forecasts require complete input features, and the dashboard checks model station and horizon before assigning a category. The exceedance F1 calculation now returns zero when all actual positives are missed. Saved artifact paths use forward slashes for portability.

The dashboard button reproduced all five saved predictions at the 27 July 2025 16:00 origin and saved them to SQLite. At the latest snapshot origin (12 November 2026 at 13:00), the one-hour estimate is 81.79 m. Longer horizons lack complete recent inputs. Refreshing those horizons withdraws superseded estimates for that same origin from the database.

Run the commands in the [project README](../README.md). Full scores, including the strict historical comparison, are in [release_validation.csv](model_results/release_validation.csv).

For examples of hydrology research code organized around configuration and evaluation, see [NeuralHydrology](https://github.com/neuralhydrology/neuralhydrology). For forecasting examples and tests organized alongside a model library, see [Darts](https://github.com/unit8co/darts).
