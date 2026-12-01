"""Simulation engine: holds the state of one simulated day and advances it.

Plain Python with no web code, so it can be tested directly.
The frontend acts as the clock: it calls step() repeatedly (no background threads).
"""

import threading
from typing import Any

from app import market, sim
from app.ledger import Ledger

DEFAULT_MARGINS = {"A": 1.0, "B": 3.0, "C": 2.0}


def time_label(interval: int) -> str:
    minutes = interval * 15
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


class Simulation:
    def __init__(
        self,
        seed: int = 42,
        houses: tuple[sim.House, ...] = sim.DEFAULT_HOUSES,
        margins: dict[str, float] | None = None,
    ) -> None:
        self.houses = houses
        self.margins = margins or DEFAULT_MARGINS
        self._lock = threading.RLock()
        self.seed = seed
        self.ledger = Ledger()
        self.reset(seed)

    # ---- control -------------------------------------------------------
    def reset(self, seed: int | None = None) -> None:
        with self._lock:
            if seed is not None:
                self.seed = seed
            self.ledger.close()
            self.data = sim.simulate_day(self.seed, self.houses)
            self.interval = 0
            self.history: list[dict[str, Any]] = []  # one record per cleared interval
            self.trades: list[dict[str, Any]] = []  # every trade, as recorded in the ledger
            self.ledger = Ledger()  # fresh in-memory ledger
            self.anchor = self.ledger.head()  # trusted copy of the latest hash

    @property
    def done(self) -> bool:
        return self.interval >= sim.STEPS_PER_DAY

    def step(self) -> dict[str, Any] | None:
        """Clear one 15-minute interval. Returns its record, or None if the day is over."""
        with self._lock:
            if self.done:
                return None
            i = self.interval
            net = {h: float(d["net_kwh"][i]) for h, d in self.data.items()}
            bids, asks = market.orders_from_net(net, margins=self.margins)
            result = market.clear_interval(bids, asks)

            for trade in result["trades"]:
                block = self.ledger.append(i, trade)
                self.trades.append({**block["payload"], "interval": i, "block": block["idx"]})
            self.anchor = self.ledger.head()

            record = {
                "interval": i,
                "time": time_label(i),
                "price": result["price"],
                "supply_kwh": sum(a[1] for a in asks),
                "demand_kwh": sum(b[1] for b in bids),
                "p2p_kwh": result["p2p_kwh"],
                "grid": result["grid"],
                "net_kwh": net,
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
        """Generation and load for one house, up to the current interval."""
        d = self.data[house_id]
        return [
            {
                "interval": i,
                "time": time_label(i),
                "gen_kwh": round(float(d["gen_kwh"][i]), 4),
                "load_kwh": round(float(d["load_kwh"][i]), 4),
            }
            for i in range(self.interval)
        ]
