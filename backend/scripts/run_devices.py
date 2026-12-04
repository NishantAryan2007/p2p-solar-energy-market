"""Run the three house devices as their own process (the 'real' IoT architecture).

Start the backend with MICROGRID_SPAWN_DEVICES=0, then in another terminal:
    python -m scripts.run_devices
Press Ctrl+C to stop them politely; kill the process to see the Last Will fire.
"""

import contextlib
import time

from app import sim
from app.bus import MqttBus
from app.config import Settings
from app.device import HouseDevice
from app.protocol import will_for


def main() -> None:
    s = Settings.from_env()
    devices = [
        HouseDevice(h.id, MqttBus(f"device-{h.id}", s.mqtt_host, s.mqtt_port, will_for(h.id)))
        for h in sim.DEFAULT_HOUSES
    ]
    for device in devices:
        device.start()
    print(f"{len(devices)} devices online ({s.mqtt_host}:{s.mqtt_port}). Ctrl+C to stop.")
    # time.sleep is interruptible by Ctrl+C on Windows; Event().wait() is not
    with contextlib.suppress(KeyboardInterrupt):
        while True:
            time.sleep(1)
    for device in devices:
        device.stop()
    print("Devices stopped.")


if __name__ == "__main__":
    main()
