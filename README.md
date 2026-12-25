# P2P Solar Microgrid

[![CI](https://github.com/NishantAryan2007/p2p-solar-energy-market/actions/workflows/ci.yml/badge.svg)](https://github.com/NishantAryan2007/p2p-solar-energy-market/actions/workflows/ci.yml)

A **simulated** peer-to-peer solar energy market. Software "smart meters" publish their readings over MQTT, a double-auction market clears neighbour-to-neighbour trades every 15 minutes, and every trade is recorded in a tamper-evident hash-chained ledger. A LightGBM forecaster, trained and tested on real solar data, is evaluated offline to see how much forecast quality matters to the market.

![Dashboard demo](docs/demo.gif)

> Everything here is a simulation. There is no real hardware or grid, the devices are Python programs, and the ledger is a hash chain, not a blockchain.

## What it does

- **IoT layer:** one simulated device per house publishes generation and load over **MQTT** (Mosquitto). Device status is a *retained* message with a **Last Will**, so the dashboard shows a device going offline the moment it crashes.
- **Market:** a periodic **double auction** with a uniform clearing price (midpoint of the last matched bid and ask, FCFS on ties). Unmatched energy settles with the main grid at the retail and feed-in prices.
- **Ledger:** every trade is a block in a SQLite **hash chain** (SHA-256). A "Tamper" button edits a stored trade, and verification flags the exact block. Verification also checks a saved head hash, because a plain hash chain can be rewritten end to end.
- **Dashboard:** React + Recharts. Per-house generation and load, market panel, balances, trade feed, device badges and the ledger status.
- **Forecasting:** a LightGBM model per lead time (15, 30 and 60 minutes) on the public Kaggle *Solar Power Generation Data* (Plant 1), compared against persistence, climatology and scaled persistence on rolling test windows, plus a market-cost experiment.

## Architecture

The layers map onto the standard four-layer IoT architecture: perception (devices), network (MQTT over TCP), processing (backend) and application (dashboard).

```mermaid
flowchart LR
    D["House devices A B C"] <-->|"MQTT: clock, readings, status"| B[("Mosquitto broker")]
    B <--> E["Backend FastAPI: engine, double auction, ledger"]
    E --- L[("SQLite hash chain")]
    E -->|"REST, polled once per tick"| U["React dashboard"]
```

One simulation step:

1. The dashboard calls `POST /sim/step`. The frontend is the clock, so no background threads are needed.
2. The engine publishes a tick on `grid/clock`.
3. Each device answers on `grid/house/<id>/reading`.
4. When all readings are in (or a 2-second timeout passes), the engine runs the auction and appends the trades to the ledger. A silent device is reported as missing for that interval.

## Quick start

Requirements: Python 3.11+, Node 20+, and a local [Mosquitto](https://mosquitto.org/download/) broker on `localhost:1883`.

```powershell
git clone https://github.com/NishantAryan2007/p2p-solar-energy-market.git
cd p2p-solar-energy-market\backend
python -m venv .venv
.venv\Scripts\activate            # Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
python -m uvicorn app.main:app --reload
```

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173> and press **Play**. API docs are at <http://127.0.0.1:8000/docs>.

### Try the crash demo

Run the devices as their own process, then kill it:

```powershell
$env:MICROGRID_SPAWN_DEVICES = "0"        # backend terminal, before starting uvicorn
python -m scripts.run_devices             # separate terminal, venv active
```

Kill the devices terminal while the day is playing. The badges turn red (the broker publishes the Last Will) and the market panel reports "No reading from". Restart `run_devices` and they recover. Do not run `run_devices` while the backend is also spawning devices, since both would use the same MQTT client IDs.

### Settings

| Variable | Default | Meaning |
|---|---|---|
| `MICROGRID_BUS` | `mqtt` | `mqtt` (real broker) or `memory` (no broker, used by the tests) |
| `MQTT_HOST` / `MQTT_PORT` | `127.0.0.1` / `1883` | Broker address |
| `MICROGRID_SPAWN_DEVICES` | `1` | `0` if the devices run as a separate process |

## Forecasting results

**Data:** Kaggle *Solar Power Generation Data* (Ani Kannal), Plant 1, 34 days at 15-minute resolution. The files are not included. Download them from Kaggle (subject to its license) into `backend/data/raw/`.

**Method:** capacity factor (plant power divided by its observed peak) is forecast 1, 2 and 4 steps ahead using only information available at that time. The last 15 days are used as three rolling 5-day test windows, and each window trains on all earlier days. Hyperparameters were fixed in advance, so nothing was tuned on test days. A test confirms the features cannot look ahead.

**Accuracy** (daylight intervals, MAE in % of plant capacity):

| Lead time | Naive persistence | Best simple baseline | LightGBM |
|---|---|---|---|
| 15 min | 8.54 | 7.72 (scaled persistence) | **7.28** |
| 30 min | 11.77 | 9.61 (scaled persistence) | **8.86** |
| 60 min | 16.24 | 10.15 (climatology) | **9.61** |

**Does it matter to the market?** Houses place orders from a forecast, the auction clears, and the *actual* readings then decide the imbalance: a house that over-promised buys the shortfall at the retail price, and one that under-promised exports the extra at the feed-in price. Solar output is the real Plant 1 data scaled to each house, and load is simulated. In an 8-house neighbourhood (3 with solar), perfect foresight saves about 12% against grid-only. Share of that saving captured:

| Lead time | Best simple forecast | LightGBM |
|---|---|---|
| 15 min | 87.0% | **89.4%** |
| 30 min | 86.0% | **88.4%** |
| 60 min | 86.0% | **86.9%** |

LightGBM had the lowest cost in every test window at every lead time. The effect on money is small, about 0.3% of the neighbourhood's bill at 15 and 30 minutes and 0.1% at 60, because even a naive forecast captures most of the possible savings. One finding worth noting: scaled persistence has a lower forecast error than climatology at 30 minutes but costs more in the market, so a more accurate forecast is not automatically a more valuable one.

Reproduce:

```powershell
python -m scripts.baselines
python -m scripts.evaluate_forecast
python -m scripts.run_experiment
```

## Design decisions

- **Hash chain, not a blockchain.** The goal is tamper evidence, so a chain in SQLite is enough. A real deployment would add signed meter data and consensus.
- **Double auction with one price per interval.** It matches the highest-value trades first and treats everyone in an interval alike.
- **A message-bus interface with two implementations** (MQTT and in-memory), so 98 tests run without a broker, and CI needs none.
- **Validated, idempotent messaging.** Readings are validated on arrival, a device can only report for itself, and QoS 1 duplicates are harmless.
- **Deterministic runs.** One seed drives the simulation, and houses are ordered by id rather than network arrival, so results are reproducible.

## Limitations

- Simulation only: no real devices, and prices and margins are illustrative.
- The dashboard market places orders from actual readings. The forecasting experiment runs **offline** and is not yet wired into the live MQTT flow.
- Load is simulated, and the forecasting data is one plant over 34 days in one season, with 15 test days and no significance test.
- The broker has no authentication and listens on localhost only. State lives in memory, and the tamper endpoint is for demonstration.
- Money is stored as floats, which is fine for a simulation but not for a real ledger.

## Project layout

```
backend/
  app/          sim, market, settlement, ledger, engine, bus, device, protocol, main (FastAPI)
  app/forecast/ data loader, baselines, features, LightGBM models, evaluation, experiment
  scripts/      run_devices, evaluate_forecast, run_experiment, ledger_demo, ...
  tests/        98 unit tests, plus 2 integration tests that need a real broker
frontend/       React + Vite + Recharts dashboard
docs/steps/     a short log of each build step
.github/workflows/ci.yml   ruff + pytest on every push
```

## Development

```powershell
cd backend
.\check.ps1            # ruff, format check and tests, using your current environment
.\check.ps1 -Clean     # the same in a fresh environment, like CI
python -m pytest -m integration    # tests against a real broker (stop the backend first)
```

## Roadmap

- Send forecasts through MQTT so the live market runs on predictions.
- Batteries and a more varied neighbourhood, to let storage shift solar into the evening.
- Signed meter readings and authenticated MQTT.

## License

See [LICENSE](LICENSE). The dataset is not included and carries its own license.
