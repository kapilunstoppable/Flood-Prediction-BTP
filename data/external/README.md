# Import a government-issued water-level time series

The project currently lacks a verified stage time series for the recommended Neamatighat target station. Add the original provider file here only after receiving it through an authorized government/data-request route. Keep the provider-issued file unchanged.

`src.import_user_data` accepts a CSV with a timestamp column and a level column. It writes the original file under this folder, validates metre units and duplicate timestamps, and creates `data/processed/model_input.csv` for downstream use.

Example:

```powershell
python -m src.import_user_data data/external/provider_file.csv `
  --station Neamatighat `
  --timestamp-column "Data Acquisition Time" `
  --level-column "Water Level (m)" `
  --unit m `
  --timezone-note "Timestamp clock as stated by provider" `
  --agency "CWC" `
  --source-url "https://official-source.example/dataset"
```

If the provider file also contains verified rainfall aligned to the same station clock, add `--rainfall-column "Rainfall (mm)"`. The import writes that column as `rainfall_mm`; do not include a nearby gauge until its location and timestamps have been validated.

The training gate reads the documented source review in `config.yaml`. The current CWC FFS series is enabled after station-code/location checks and a CWC bulletin cross-check; its timezone and independent gauge-zero metadata remain unresolved and are described in the report. For any alternate series, document its station identity, units, gauge reference, clock, and outlier handling before enabling it. Never set the flag just to bypass the gate.

The [official data request draft](official_data_request_draft.md) summarizes the station, time period, metadata, and institutional details needed for a provider request. The student and supervisor must complete it and follow the agency's current process; no request is sent by this project.
