# PROJECT_NOTES.md
Paste this file at the start of every new Claude chat. Update it after every step.

## Project
Forecast-driven P2P solar energy market simulation.
Pitch: "Simulated IoT devices stream readings over MQTT, an ML model forecasts solar output,
houses trade surplus energy in a double auction, and a hash-chained ledger records every trade."
Purpose: LinkedIn/GitHub portfolio (not a university assignment). Pairs with NPTEL IoT course (IIT KGP).
Owner: AI/ML student, strong Python, beginner in IoT. Windows, VS Code, CPU only, no hardware.
Repo: https://github.com/NishantAryan2007/p2p-solar-energy-market

## Working style (how Claude should help)
- Senior-developer tone. Give commands for each step, then code with a short note on what each file does.
- Simple format: no long theory unless asked. Explain anything special in a line or two.
- Test logic-heavy code before giving it. Say clearly what is done vs planned.
- Free-tier Claude: keep one chat per step, and recap from this file.

## Honesty rules (README and posts)
- Say: "simulated devices", "hash-chained ledger", "market simulation".
- Never say: "blockchain platform". Never imply a real grid or real hardware.

## Folder layout (D:\microgrid)
```
.gitignore, README.md, PROJECT_NOTES.md
backend/
  .venv/  requirements.txt  pytest.ini
  app/      __init__.py  sim.py  market.py
  scripts/  plot_day.py  run_day.py
  tests/    __init__.py  test_sim.py  test_market.py
```

## Terminal rules
- Python commands (python, pytest, pip, uvicorn): terminal showing `(.venv)` and ending in `\backend>`.
- Git commands: any terminal, run from D:\microgrid (cd ..).
- Activate venv: `.venv\Scripts\activate` from backend.

## Decisions (final)
| Area | Decision |
|---|---|
| Backend | Python, FastAPI, NumPy |
| Messaging | MQTT, local Mosquitto broker, paho-mqtt (v2 callback API) |
| Market | Periodic double auction, uniform clearing price = midpoint of last matched bid and ask, FCFS tie-break, grid backstop (retail 15, feed-in 5, illustrative) |
| Bids/asks | ask = feed_in + margin, bid = retail - margin; per-house margins (currently A=1, B=3, C=2) |
| Settlement (planned) | Houses commit quantities from forecasts, settle against actual readings, imbalance goes to grid at worse price |
| Baselines (planned) | Pro-rata and grid-only, for comparison numbers |
| Ledger (planned) | SQLite hash chain, SHA-256, sort_keys=True, round floats before hashing |
| ML (planned) | LightGBM on a real public solar dataset (Kaggle Solar Power Generation Data, verify availability) |
| Frontend (planned) | React + Vite + Recharts, polling every 1 s |
| Time step | 15 min, 96 intervals per day, energy in kWh per interval |
| Reproducibility | One seed drives all simulation randomness (default 42) |

## Status
- [x] Step 1: repo skeleton, venv, config, .gitignore
- [x] Step 2: sim.py (solar + load for houses A, B, C) with tests and plot script
- [x] Step 3: market.py (double auction), run_day.py; 17 tests passing
- [ ] Step 4: ledger.py (SQLite hash chain), tamper and verify tests
- [ ] Step 5: FastAPI endpoints, then React dashboard
- [ ] Layer 2: MQTT device scripts and Mosquitto
- [ ] Layer 3: LightGBM forecaster, commitment/settlement, baselines
- [ ] Layer 4: deploy, demo GIF, README with architecture diagram

## Results so far (seed 42, illustrative prices)
- 39 trades, 5.95 kWh traded peer-to-peer; grid import 45.25 kWh, export 32.05 kWh
- Total cost 577.99 grid-only vs 518.49 with P2P (saving 59.50, about 10%)
- Finding: little P2P volume because solar surplus is at midday while House C
  consumes in morning and evening. Motivates a battery upgrade later.

## Study status
- Done (practice only): MQTT pub/sub in Python, QoS, retained, LWT; hash-chain blockchain classes
- Done (concepts + code in project): double auction, clearing price, FCFS
- Not started: IoT architecture (NPTEL), ML (LightGBM)

## Open questions / later
- Battery model as upgrade
- Smarter bidding strategies (currently fixed margins)
- Auction gaming is out of scope: mention as future work