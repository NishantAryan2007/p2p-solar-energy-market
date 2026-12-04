# Step 8 / Layer 3a: solar data loader and baselines (done)

## What was added
- app/forecast/data.py: load_plant1() builds one 15-minute DataFrame (96 rows/day) from the
  Kaggle Plant 1 files. Handles the two date formats, averages AC power per reporting
  inverter, leaves missing intervals as NaN (no interpolation). split_by_day() is chronological.
- app/forecast/baselines.py: persistence (15/30/60 min), same-time-yesterday, climatology.
- scripts/baselines.py: `python -m scripts.baselines` prints data summary + baseline table.
- tests/test_forecast_data.py: 10 tests on synthetic CSVs in the real formats.
- New dependency: pandas.

## Dataset facts (measured)
- 34 days, 2020-05-15 to 2020-06-17, 3264 intervals, 22 inverters.
- Missing generation: 140 intervals across 16 days, worst 31/96 (05-21, 05-29). No whole day missing.
- Missing weather: 82 intervals.
- capacity_factor = mean AC per reporting inverter / 1325.0 kW (peak mean per inverter).

## Baselines, last 7 days (MAE in % of capacity, daylight intervals only)
| Baseline | MAE | RMSE |
|---|---|---|
| Persistence 15 min | 7.38 | 10.23 |
| Persistence 30 min | 10.84 | 13.98 |
| Persistence 60 min | 15.02 | 18.22 |
| Same-time-yesterday | 12.52 | 17.46 |
| Climatology | 10.50 | 14.13 |
~340 daylight intervals per row; 7 days is a small sample, treat as a ballpark.

## Decisions
- Primary forecast horizon: 60 min (4 steps); also report 15 and 30 min. (Proposed, confirm in 3b.)
- Model must beat climatology, not only yesterday.
- No leakage: features limited to lagged generation, lagged weather, time of day.
  No irradiation of the target interval (no weather forecast available). State in README.
- 3b: rolling test windows, skip heavily-gapped days when choosing them.