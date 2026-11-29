from dataclasses import asdict

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from app.engine import Simulation

app = FastAPI(title="P2P Solar Microgrid", version="0.1.0")

# Allow the React dev server (Vite) to call this API from the browser
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

engine = Simulation()


# ---- simulation control ------------------------------------------------
@app.get("/sim/state")
def sim_state():
    return engine.state()


@app.post("/sim/reset")
def sim_reset(seed: int = Query(42, ge=0)):
    engine.reset(seed)
    return engine.state()


@app.post("/sim/step")
def sim_step(n: int = Query(1, ge=1, le=96)):
    """Advance n intervals. The frontend calls this on a timer to 'play' the day."""
    stepped = 0
    for _ in range(n):
        if engine.step() is None:
            break
        stepped += 1
    return {**engine.state(), "stepped": stepped}


# ---- data --------------------------------------------------------------
@app.get("/houses")
def houses():
    latest = engine.history[-1]["net_kwh"] if engine.history else {}
    return [{**asdict(h), "latest_net_kwh": latest.get(h.id)} for h in engine.houses]


@app.get("/houses/{house_id}/readings")
def house_readings(house_id: str):
    if house_id not in engine.data:
        raise HTTPException(404, f"Unknown house '{house_id}'")
    return engine.readings(house_id)


@app.get("/market/current")
def market_current():
    """The most recently cleared interval, or null if nothing has run yet."""
    return engine.history[-1] if engine.history else None


@app.get("/market/history")
def market_history():
    return engine.history


@app.get("/trades")
def trades(limit: int = Query(50, ge=1, le=500)):
    return engine.trades[-limit:]


@app.get("/balances")
def balances():
    return engine.ledger.balances()


# ---- ledger ------------------------------------------------------------
@app.get("/ledger")
def ledger_blocks(limit: int = Query(50, ge=1, le=500)):
    return {"head": engine.ledger.head(), "blocks": engine.ledger.blocks(limit)}


@app.get("/ledger/verify")
def ledger_verify():
    # Uses the saved anchor, so even a full rewrite of all hashes is caught
    return engine.ledger.verify(expected_head=engine.anchor)


@app.post("/ledger/tamper")
def ledger_tamper(idx: int = Query(..., ge=0), kwh: float = Query(50.0, ge=0)):
    """DEMO ONLY: edit a stored trade without fixing hashes, so verify() turns red."""
    if not engine.ledger.tamper_for_demo(idx, kwh):
        raise HTTPException(404, f"No block {idx}")
    return {"tampered": idx}