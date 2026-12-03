"""Simulation engine: advances the simulated day by asking the devices for readings.

Flow of one step():
  1. publish a clock tick on MQTT
  2. each house device answers with a MeterReading
  3. when all readings are in (or a timeout passes), run the auction and record the trades

Plain Python with no web code. The frontend is the clock: it calls step() repeatedly.
"""

import logging
import threading
from typing import Any

from pydantic import ValidationError

from app import market, sim
from app.bus import MessageBus
from app.ledger import Ledger
from app.protocol import (
    CLOCK_TOPIC,
    READINGS_FILTER,
    STATUS_FILTER,
    MeterReading,
    Tick,
    house_from_topic,
)

log = logging.getLogger(__name__)

DEFAULT_MARGINS = {"A": 1.0, "B": 3.0, "C": 2.0}


def time_label(interval: int) -> str:
    minutes = interval * 15
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


class Simulation:
    def __init__(
        self,
        bus: MessageBus,
        seed: int = 42,
        houses: tuple[sim.House, ...] = sim.DEFAULT_HOUSES,
        margins: dict[str, float] | None = None,
        timeout_s: float = 2.0,
    ) -> None:
        self.bus = bus
        self.houses = houses
        self.margins = margins or DEFAULT_MARGINS
        self.timeout_s = timeout_s
        self.seed = seed
        self._house_ids = {h.id for h in houses}
        self._cond = threading.Condition(threading.RLock())
        self.device_status: dict[str, str] = {h.id: "unknown" for h in houses}
        self.ledger = Ledger()
        self.reset(seed)
        bus.subscribe(READINGS_FILTER, self._on_reading)
        bus.subscribe(STATUS_FILTER, self._on_status)

    # ---- control -------------------------------------------------------
    def reset(self, seed: int | None = None) -> None:
        with self._cond:
            if seed is not None:
                self.seed = seed
            self.ledger.close()
            self.ledger = Ledger()  # fresh in-memory ledger
            self.interval = 0
            self.history: list[dict[str, Any]] = []  # one record per cleared interval
            self.trades: list[dict[str, Any]] = []  # every trade, as recorded in the ledger
            self.received: dict[str, list[dict[str, Any]]] = {h: [] for h in self._house_ids}
            self._pending: dict[str, MeterReading] = {}
            self._expecting: int | None = None
            self.anchor = self.ledger.head()  # trusted copy of the latest hash

    @property
    def done(self) -> bool:
        return self.interval >= sim.STEPS_PER_DAY

    def step(self) -> dict[str, Any] | None:
        """Run one 15-minute interval. Returns its record, or None if the day is over."""
        with self._cond:
            if self.done:
                return None
            i = self.interval
            self._pending = {}
            self._expecting = i
            self.bus.publish(CLOCK_TOPIC, Tick(interval=i, seed=self.seed).model_dump_json())
            self._cond.wait_for(
                lambda: len(self._pending) >= len(self._house_ids), timeout=self.timeout_s
            )
            readings = dict(self._pending)
            self._expecting = None  # late readings for this interval are now ignored
            return self._clear(i, readings)

    # ---- MQTT handlers (run on the network thread) -----------------------
    def _on_reading(self, topic: str, payload: bytes) -> None:
        try:
            reading = MeterReading.model_validate_json(payload)
        except ValidationError:
            log.warning("Ignoring malformed reading on %s", topic)
            return
        if reading.house != house_from_topic(topic):  # a device may only report for itself
            log.warning("Rejected reading: topic says %s, payload says %s", topic, reading.house)
            return
        with self._cond:
            if self._expecting is None or reading.interval != self._expecting:
                return  # stale or unexpected
            if reading.house not in self._house_ids:
                return
            self._pending[reading.house] = reading  # a QoS 1 duplicate just overwrites itself
            self._cond.notify_all()

    def _on_status(self, topic: str, payload: bytes) -> None:
        house = house_from_topic(topic)
        if house in self.device_status:
            self.device_status[house] = payload.decode(errors="replace")

    # ---- the market step -----------------------------------------------
    def _clear(self, i: int, readings: dict[str, MeterReading]) -> dict[str, Any]:
        # Fixed house order (not network arrival order), so results are reproducible
        ordered = [h.id for h in self.houses if h.id in readings]
        net = {h: readings[h].gen_kwh - readings[h].load_kwh for h in ordered}
        bids, asks = market.orders_from_net(net, margins=self.margins)
        result = market.clear_interval(bids, asks)

        for trade in result["trades"]:
            block = self.ledger.append(i, trade)
            self.trades.append({**block["payload"], "interval": i, "block": block["idx"]})
        self.anchor = self.ledger.head()

        for h in ordered:
            self.received[h].append(
                {
                    "interval": i,
                    "time": time_label(i),
                    "gen_kwh": round(readings[h].gen_kwh, 4),
                    "load_kwh": round(readings[h].load_kwh, 4),
                }
            )
        record = {
            "interval": i,
            "time": time_label(i),
            "price": result["price"],
            "supply_kwh": sum(a[1] for a in asks),
            "demand_kwh": sum(b[1] for b in bids),
            "p2p_kwh": result["p2p_kwh"],
            "grid": result["grid"],
            "net_kwh": net,
            "missing": sorted(self._house_ids - set(readings)),  # devices that did not answer
        }
        self.history.append(record)
        self.interval += 1
        return record

    # ---- read helpers --------------------------------------------------
    def state(self) -> dict[str, Any]:
        return {
            "seed": self.seed,
            "interval": self.interval,
            "total_intervals": sim.STEPS_PER_DAY,
            "done": self.done,
            "time": time_label(min(self.interval, sim.STEPS_PER_DAY - 1)),
        }

    def readings(self, house_id: str) -> list[dict[str, Any]]:
        """Readings this house's device has reported so far."""
        return list(self.received[house_id])
