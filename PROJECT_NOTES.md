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
- Progress lives in docs/steps/. Paste this file plus the latest step file(s) into a new chat.

## Honesty rules (README and posts)
- Say: "simulated devices", "hash-chained ledger", "market simulation".
- Never say: "blockchain platform". Never imply a real grid or real hardware.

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

## Study status
- Done (practice only): MQTT pub/sub in Python, QoS, retained, LWT; hash-chain blockchain classes
- Done (concepts + code in project): double auction, clearing price, FCFS
- Not started: IoT architecture (NPTEL), ML (LightGBM)

## Open questions / later
- Battery model as upgrade
- Smarter bidding strategies (currently fixed margins)
- Auction gaming is out of scope: mention as future work