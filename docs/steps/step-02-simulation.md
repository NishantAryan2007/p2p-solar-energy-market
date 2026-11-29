# Step 2: Solar and load simulation (done)
- Files: app/sim.py, scripts/plot_day.py, tests/test_sim.py (7 tests)
- 3 houses: A (5 kW PV), B (3 kW PV), C (consumer only). 96 intervals/day, kWh per interval.
- Cloud factor is shared across houses. One seed drives all randomness (default 42).
- Bug fixed: sin(pi) at sunset left tiny non-zero output at night; now exactly 0 outside daylight.
- Run: python -m scripts.plot_day [--seed N]  ->  outputs/day_seed42.png