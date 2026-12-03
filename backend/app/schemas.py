"""Response models: they validate API output and document it on the /docs page."""

from typing import Any

from pydantic import BaseModel


class SimState(BaseModel):
    seed: int
    interval: int
    total_intervals: int
    done: bool
    time: str


class StepResult(SimState):
    stepped: int


class HouseInfo(BaseModel):
    id: str
    pv_kw: float
    base_kw: float
    morning_kw: float
    evening_kw: float
    latest_net_kwh: float | None


class Reading(BaseModel):
    interval: int
    time: str
    gen_kwh: float
    load_kwh: float


class GridPosition(BaseModel):
    import_kwh: float
    export_kwh: float


class MarketRecord(BaseModel):
    interval: int
    time: str
    price: float | None
    supply_kwh: float
    demand_kwh: float
    p2p_kwh: float
    grid: dict[str, GridPosition]
    net_kwh: dict[str, float]
    missing: list[str] = []  # devices that did not report this interval


class TradeOut(BaseModel):
    seller: str
    buyer: str
    kwh: float
    price: float
    interval: int
    block: int


class Balance(BaseModel):
    earned: float
    spent: float
    kwh_sold: float
    kwh_bought: float
    net: float


class Block(BaseModel):
    idx: int
    ts: float
    interval: int
    payload: dict[str, Any]
    prev_hash: str
    hash: str


class LedgerView(BaseModel):
    head: str
    blocks: list[Block]


class VerifyResult(BaseModel):
    valid: bool
    blocks: int | None = None
    head: str | None = None
    broken_at: int | None = None
    reason: str | None = None


class TamperResult(BaseModel):
    tampered: int
