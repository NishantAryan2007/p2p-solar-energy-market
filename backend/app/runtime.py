"""Wires the engine, the message bus and the house devices together."""

from collections.abc import Callable
from dataclasses import dataclass, field

from app.bus import InMemoryBroker, InMemoryBus, MessageBus, MqttBus, Will
from app.config import Settings
from app.device import HouseDevice
from app.engine import Simulation
from app.protocol import will_for


@dataclass
class Runtime:
    engine: Simulation
    devices: list[HouseDevice] = field(default_factory=list)

    def stop(self) -> None:
        for device in self.devices:
            device.stop()
        self.engine.bus.stop()
        self.engine.ledger.close()


def start_runtime(settings: Settings) -> Runtime:
    make_bus: Callable[[str, Will | None], MessageBus]
    if settings.bus == "memory":
        broker = InMemoryBroker()

        def make_bus(client_id: str, will: Will | None = None) -> MessageBus:
            return InMemoryBus(broker, will)

    else:

        def make_bus(client_id: str, will: Will | None = None) -> MessageBus:
            return MqttBus(client_id, settings.mqtt_host, settings.mqtt_port, will)

    backend_bus = make_bus("microgrid-backend", None)
    engine = Simulation(backend_bus)  # subscribes to readings and statuses
    backend_bus.start()

    devices: list[HouseDevice] = []
    if settings.spawn_devices:
        for house in engine.houses:
            device = HouseDevice(
                house.id, make_bus(f"device-{house.id}", will_for(house.id)), engine.houses
            )
            device.start()
            devices.append(device)
    return Runtime(engine, devices)
