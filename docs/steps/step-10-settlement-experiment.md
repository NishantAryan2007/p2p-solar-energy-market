# Step 10 / Layer 3c-1: settlement model and forecast strategy experiment (done)
- Added: app/settlement.py, app/forecast/experiment.py, scripts/run_experiment.py, tests (98 passing).
  sim.py: load_profile_kw split out (results unchanged). evaluate.py: forecast_all made public.
- Settlement: orders from forecasts -> auction -> actual readings decide grid exchange (grid = actual - committed).
  Over-promise: import the shortfall at retail (15). Under-promise: export the extra at feed-in (5).
- Setup: real Plant 1 solar (capacity factor x panel size), simulated load, the same 3 rolling windows (15 test days).
  Large neighborhood = 3 prosumers + 5 consumers (high base load). Uniform margins. Load forecast = noiseless profile.
- Results, large neighborhood (perfect foresight saves about 12.1% vs grid-only).
  Share of perfect-foresight savings captured, best simple forecast -> LightGBM:
  15 min: 87.0% (scaled persistence) -> 89.4%; regret 705.6 -> 574.8 (-18.5%)
  30 min: 86.0% (climatology) -> 88.4%; regret 758.3 -> 630.7 (-16.8%)
  60 min: 86.0% (climatology) -> 86.9%; regret 756.6 -> 711.3 (-6.0%)
  In money, the gain is about 0.3% of the grid-only bill at 15/30 min and 0.1% at 60 min.
  LightGBM had the lowest regret in all 3 windows at every horizon.
- Demo neighborhood (3 houses): LightGBM regret reduction 15.3 / 14.6 / 9.2%.
- Insight: ranking by forecast MAE (3b) differs from ranking by market cost: at 30 min scaled persistence
  has lower MAE than climatology but higher regret.
- Limits: 15 test days, one plant, one season, simulated load, illustrative prices, no significance test.
- Reproduce: python -m scripts.run_experiment [--neighborhood demo]