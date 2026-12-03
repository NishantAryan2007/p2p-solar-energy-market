"""Runtime settings, read from environment variables."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    bus: str = "mqtt"  # "mqtt" (real broker) or "memory" (tests, no broker needed)
    mqtt_host: str = "127.0.0.1"
    mqtt_port: int = 1883
    spawn_devices: bool = True  # False when the devices run as their own process

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            bus=os.getenv("MICROGRID_BUS", "mqtt"),
            mqtt_host=os.getenv("MQTT_HOST", "127.0.0.1"),
            mqtt_port=int(os.getenv("MQTT_PORT", "1883")),
            spawn_devices=os.getenv("MICROGRID_SPAWN_DEVICES", "1") == "1",
        )
