"""Engine + devices talking over the in-memory bus (same code path as real MQTT)."""

import pytest

from app import market, sim
from app.bus import InMemoryBroker, InMemoryBus
from app.device import HouseDevice
from app.engine import DEFAULT_MARGINS, Simulation
from app.protocol import (
    CLOCK_TOPIC,
    MeterReading,
    reading_topic,
    will_for,
)


def build(device_ids=("A", "B", "C"), timeout_s=0.05):
    broker = InMemoryBroker()
    engine = Simulation(InMemoryBus(broker), timeout_s=timeout_s)
    devices = {}
    for h in device_ids:
        devices[h] = HouseDevice(h, InMemoryBus(broker, will_for(h)))
        devices[h].start()
    return broker, engine, devices


def run_day(engine):
    while engine.step() is not None:
        pass


def test_devices_report_online():
    _, engine, _ = build()
    assert engine.device_status == {"A": "online", "B": "online", "C": "online"}


def test_message_path_gives_same_result_as_direct_simulation():
    _, engine, _ = build()
    run_day(engine)

    data = sim.simulate_day(42)
    expected_p2p = 0.0
    for i in range(sim.STEPS_PER_DAY):
        net = {h: float(d["net_kwh"][i]) for h, d in data.items()}
        bids, asks = market.orders_from_net(net, margins=DEFAULT_MARGINS)
        expected_p2p += market.clear_interval(bids, asks)["p2p_kwh"]

    assert sum(r["p2p_kwh"] for r in engine.history) == pytest.approx(expected_p2p)
    assert len(engine.trades) == 39
    assert engine.ledger.verify(expected_head=engine.anchor)["valid"] is True


def test_missing_device_is_reported_and_excluded():
    _, engine, _ = build(device_ids=("A", "C"))  # B never starts
    record = engine.step()
    assert record["missing"] == ["B"]
    assert "B" not in record["net_kwh"]


def test_crashed_device_shows_offline_via_last_will():
    _, engine, devices = build()
    devices["B"].stop(crash=True)
    assert engine.device_status["B"] == "offline"
    assert engine.step()["missing"] == ["B"]


def test_reset_with_new_seed_changes_device_data():
    _, engine, _ = build()
    first = engine.step()["net_kwh"]
    engine.reset(seed=7)
    assert engine.step()["net_kwh"] != first


def test_malformed_reading_is_ignored():
    broker, engine, _ = build()
    broker.publish(reading_topic("A"), b"not json")
    assert engine.step()["missing"] == []


def test_forged_reading_is_rejected():
    broker, engine, _ = build(device_ids=("A", "C"))
    forged = MeterReading(house="A", interval=0, gen_kwh=99.0, load_kwh=0.0)
    # B's topic carries a payload that claims to be house A
    broker.subscribe(
        CLOCK_TOPIC,
        lambda t, p: broker.publish(reading_topic("B"), forged.model_dump_json().encode()),
    )
    record = engine.step()
    assert record["missing"] == ["B"]
    assert record["net_kwh"]["A"] != 99.0
