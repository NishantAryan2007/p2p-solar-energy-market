from dataclasses import asdict
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from app.engine import Simulation
from app.schemas import (
    Balance,
    HouseInfo,
    LedgerView,
    MarketRecord,
    Reading,
    SimState,
    StepResult,
    TamperResult,
    TradeOut,
    VerifyResult,
)

app = FastAPI(
    title="P2P Solar Microgrid",
    version="0.1.0",
    description="Simulated peer-to-peer solar energy market with a hash-chained ledger.",
)

# Allow the React dev server (Vite) to call this API from the browser
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

engine = Simulation()


# ---- simulation control ------------------------------------------------
@app.get("/sim/state", response_model=SimState, tags=["simulation"])
def sim_state() -> dict[str, Any]:
    return engine.state()


@app.post("/sim/reset", response_model=SimState, tags=["simulation"])
def sim_reset(seed: int = Query(42, ge=0)) -> dict[str, Any]:
    engine.reset(seed)
    return engine.state()


@app.post("/sim/step", response_model=StepResult, tags=["simulation"])
def sim_step(n: int = Query(1, ge=1, le=96)) -> dict[str, Any]:
    """Advance n intervals. The frontend calls this on a timer to 'play' the day."""
    stepped = 0
    for _ in range(n):
        if engine.step() is None:
            break
        stepped += 1
    return {**engine.state(), "stepped": stepped}


# ---- data --------------------------------------------------------------
@app.get("/houses", response_model=list[HouseInfo], tags=["data"])
def houses() -> list[dict[str, Any]]:
    latest = engine.history[-1]["net_kwh"] if engine.history else {}
    return [{**asdict(h), "latest_net_kwh": latest.get(h.id)} for h in engine.houses]


@app.get("/houses/{house_id}/readings", response_model=list[Reading], tags=["data"])
def house_readings(house_id: str) -> list[dict[str, Any]]:
    if house_id not in engine.data:
        raise HTTPException(404, f"Unknown house '{house_id}'")
    return engine.readings(house_id)


@app.get("/market/current", response_model=MarketRecord | None, tags=["market"])
def market_current() -> dict[str, Any] | None:
    """The most recently cleared interval, or null if nothing has run yet."""
    return engine.history[-1] if engine.history else None


@app.get("/market/history", response_model=list[MarketRecord], tags=["market"])
def market_history() -> list[dict[str, Any]]:
    return engine.history


@app.get("/trades", response_model=list[TradeOut], tags=["market"])
def trades(limit: int = Query(50, ge=1, le=500)) -> list[dict[str, Any]]:
    return engine.trades[-limit:]


@app.get("/balances", response_model=dict[str, Balance], tags=["market"])
def balances() -> dict[str, dict[str, float]]:
    return engine.ledger.balances()


# ---- ledger ------------------------------------------------------------
@app.get("/ledger", response_model=LedgerView, tags=["ledger"])
def ledger_blocks(limit: int = Query(50, ge=1, le=500)) -> dict[str, Any]:
    return {"head": engine.ledger.head(), "blocks": engine.ledger.blocks(limit)}


@app.get(
    "/ledger/verify",
    response_model=VerifyResult,
    response_model_exclude_none=True,
    tags=["ledger"],
)
def ledger_verify() -> dict[str, Any]:
    # Uses the saved anchor, so even a full rewrite of all hashes is caught
    return engine.ledger.verify(expected_head=engine.anchor)


@app.post("/ledger/tamper", response_model=TamperResult, tags=["ledger"])
def ledger_tamper(idx: int = Query(..., ge=0), kwh: float = Query(50.0, ge=0)) -> dict[str, int]:
    """DEMO ONLY: edit a stored trade without fixing hashes, so verify() turns red."""
    if not engine.ledger.tamper_for_demo(idx, kwh):
        raise HTTPException(404, f"No block {idx}")
    return {"tampered": idx}
