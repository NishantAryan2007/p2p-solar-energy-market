import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True, scope="module")
def running_app():
    """Run the app's startup and shutdown (it wires the devices and the message bus)."""
    with client:
        yield


@pytest.fixture(autouse=True)
def fresh_day():
    """Every test starts from a clean seed-42 day."""
    client.post("/sim/reset?seed=42")


def run_full_day():
    return client.post("/sim/step?n=96").json()


def test_state_after_reset():
    s = client.get("/sim/state").json()
    assert s["interval"] == 0 and s["done"] is False and s["total_intervals"] == 96


def test_reset_changes_seed():
    assert client.post("/sim/reset?seed=7").json()["seed"] == 7


def test_step_advances_one_interval():
    r = client.post("/sim/step").json()
    assert r["stepped"] == 1 and r["interval"] == 1


def test_full_day_then_stops():
    r = run_full_day()
    assert r["done"] is True and r["stepped"] == 96
    assert client.post("/sim/step").json()["stepped"] == 0


def test_market_current_is_null_before_start():
    assert client.get("/market/current").json() is None


def test_market_current_after_step():
    client.post("/sim/step?n=3")
    m = client.get("/market/current").json()
    assert m["interval"] == 2 and m["time"] == "00:30"


def test_houses():
    h = client.get("/houses").json()
    assert [x["id"] for x in h] == ["A", "B", "C"]


def test_readings_grow_with_time():
    client.post("/sim/step?n=10")
    r = client.get("/houses/A/readings").json()
    assert len(r) == 10 and r[0]["time"] == "00:00"


def test_unknown_house_is_404():
    assert client.get("/houses/Z/readings").status_code == 404


def test_trades_match_ledger_after_full_day():
    run_full_day()
    trades = client.get("/trades?limit=500").json()
    ledger = client.get("/ledger?limit=500").json()
    assert len(trades) == 39  # seed 42 is deterministic
    assert len(ledger["blocks"]) == len(trades)


def test_balances_net_to_zero():
    run_full_day()
    b = client.get("/balances").json()
    assert sum(a["net"] for a in b.values()) == pytest.approx(0.0, abs=1e-3)


def test_ledger_verifies_after_day():
    run_full_day()
    assert client.get("/ledger/verify").json()["valid"] is True


def test_tamper_is_detected_and_reset_heals():
    run_full_day()
    assert client.post("/ledger/tamper?idx=5&kwh=50").status_code == 200
    v = client.get("/ledger/verify").json()
    assert v["valid"] is False and v["broken_at"] == 5
    client.post("/sim/reset?seed=42")
    run_full_day()
    assert client.get("/ledger/verify").json()["valid"] is True


def test_tamper_unknown_block_is_404():
    assert client.post("/ledger/tamper?idx=999").status_code == 404


def test_invalid_step_count_is_rejected():
    assert client.post("/sim/step?n=0").status_code == 422


def test_openapi_documents_response_models():
    schemas = client.get("/openapi.json").json()["components"]["schemas"]
    for name in ("MarketRecord", "TradeOut", "VerifyResult", "Balance"):
        assert name in schemas


def test_verify_omits_empty_fields():
    run_full_day()
    body = client.get("/ledger/verify").json()
    assert body["valid"] is True and "reason" not in body
