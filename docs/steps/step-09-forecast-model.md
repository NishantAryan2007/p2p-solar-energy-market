# Step 9 / Layer 3b: LightGBM forecaster and rolling evaluation (done)
- Added: app/forecast/features.py (leak-free features), models.py (LightGBM per horizon, save/load),
  evaluate.py (rolling windows), scripts/evaluate_forecast.py, tests (83 total passing).
- Method: 3 rolling test windows of 5 days (the last 15 of 34 days), train on all earlier days.
  Daylight intervals only (irradiation > 0.01), same rows (n ~ 730) for every method.
  Hyperparameters fixed in advance (L1 objective, 8 leaves, 200 rounds); no tuning on test windows.
- Results, MAE in % of capacity (best simple baseline -> LightGBM):
  15 min: 7.72 (scaled persistence) -> 7.28 (-5.7%)
  30 min: 9.61 (scaled persistence) -> 8.86 (-7.9%)
  60 min: 10.15 (climatology) -> 9.61 (-5.3%)
  Naive persistence: 8.54 / 11.77 / 16.24.
- LightGBM beat the best baseline in all 3 windows at 15 and 30 min. At 60 min it tied in window 1.
- Limits: one plant, 34 days (May-June 2020), 15 test days, no confidence intervals, one season.
  Persistence 15-min MAE was 7.38 on the 3a 7-day split vs 8.54 pooled here (window sensitivity).
- Reproduce: python -m scripts.evaluate_forecast