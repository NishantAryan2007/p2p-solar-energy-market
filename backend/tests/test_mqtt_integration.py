"""Runs against a REAL MQTT broker on localhost:1883.

    python -m pytest -m integration

Stop the dev backend first: both would use the same topics.
"""

import socket
import time
import uuid

import pytest

from app.bus import MqttBus
from app.device import HouseDevice
from app.engine import Simulation
from app.protocol import will_for


def broker_available() -> bool:
    try:
        with socket.create_connection(("127.0.0.1", 1883), timeout=0.5):
            return True
    except OSError:
        return False


pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not broker_available(), reason="no MQTT broker on localhost:1883"),
]


def wait_for(condition, timeout=3.0):
    end = time.time() + timeout
    while time.time() < end:
        if condition():
            return True
        time.sleep(0.02)
    return False


@pytest.fixture
def system():
    tag = uuid.uuid4().hex[:6]  # unique client ids, so runs never kick each other off
    engine = Simulation(MqttBus(f"test-backend-{tag}"))
    engine.bus.start()
    devices = {}
    for h in ("A", "B", "C"):
        devices[h] = HouseDevice(h, MqttBus(f"test-{h}-{tag}", will=will_for(h)))
        devices[h].start()
    assert wait_for(lambda: all(v == "online" for v in engine.device_status.values()))
    yield engine, devices
    for d in devices.values():
        d.stop()
    engine.bus.stop()


def test_full_day_over_real_mqtt(system):
    engine, _ = system
    while engine.step() is not None:
        pass
    assert len(engine.trades) == 39
    assert all(r["missing"] == [] for r in engine.history)
    assert engine.ledger.verify(expected_head=engine.anchor)["valid"] is True


def test_last_will_fires_when_a_device_crashes(system):
    engine, devices = system
    devices["B"].stop(crash=True)
    assert wait_for(lambda: engine.device_status["B"] == "offline")
