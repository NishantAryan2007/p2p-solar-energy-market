# Layer 3 plan: forecast-driven bidding
- Dataset: Kaggle "Solar Power Generation Data" (Ani Kannal), Plant 1 only (Plant 2 is noisy).
  34 days, 15-minute. Raw files go in backend/data/raw/ and are NOT committed.
- Task: forecast a house's generation for the next interval(s). Horizon to decide (15-60 min).
- Scaling: sum inverter AC power -> plant capacity factor -> multiply by each house's pv_kw.
- Baselines: persistence (last value) and same-time-yesterday. Model: LightGBM.
- Split by day (train on early days, test on later days). Never a random split.
- Open decision: devices replay real held-out days (recommended) vs keep the formula simulation.
- Market (stage 3c): houses commit orders from forecasts, settle against actual readings,
  imbalance goes to the grid at the worse price. Strategies compared: grid-only,
  perfect foresight, persistence forecast, LightGBM forecast.
- Report only measured numbers. Limitations to state: 34 days, simulated load,
  plant-scale data scaled to homes, short forecast horizon.
- Stages: 3a explore + baselines, 3b train + evaluate, 3c integrate commit/settle, 3d experiment + README numbers.