"""A simulated IoT device: one per house.

It plays the role of a smart meter. It listens for the backend's clock, then publishes
its generation and load for that interval as an MQTT message.
"""

import logging

from pydantic import ValidationError

from app import sim
from app.bus import MessageBus
from app.protocol import (
    CLOCK_TOPIC,
    OFFLINE,
    ONLINE,
    MeterReading,
    Tick,
    reading_topic,
    status_topic,
)

log = logging.getLogger(__name__)


class HouseDevice:
    def __init__(
        self,
        house_id: str,
        bus: MessageBus,
        houses: tuple[sim.House, ...] = sim.DEFAULT_HOUSES,
    ) -> None:
        self.house_id = house_id
        self.bus = bus
        self.houses = houses
        self._seed: int | None = None
        self._series: dict[str, sim.Series] = {}

    def start(self) -> None:
        self.bus.start()
        self.bus.subscribe(CLOCK_TOPIC, self._on_tick)
        self.bus.publish(status_topic(self.house_id), ONLINE, retain=True)

    def stop(self, *, crash: bool = False) -> None:
        """crash=True drops the connection silently, so the broker sends the Last Will."""
        if not crash:
            self.bus.publish(status_topic(self.house_id), OFFLINE, retain=True)
        self.bus.stop(clean=not crash)

    def _on_tick(self, topic: str, payload: bytes) -> None:
        try:
            tick = Tick.model_validate_json(payload)
        except ValidationError:
            log.warning("Ignoring malformed tick: %r", payload)
            return
        if tick.interval >= sim.STEPS_PER_DAY:
            return
        if tick.seed != self._seed:  # new simulated day: regenerate this house's sensor data
            self._series = sim.simulate_day(tick.seed, self.houses)[self.house_id]
            self._seed = tick.seed
        reading = MeterReading(
            house=self.house_id,
            interval=tick.interval,
            gen_kwh=float(self._series["gen_kwh"][tick.interval]),
            load_kwh=float(self._series["load_kwh"][tick.interval]),
        )
        self.bus.publish(reading_topic(self.house_id), reading.model_dump_json())
