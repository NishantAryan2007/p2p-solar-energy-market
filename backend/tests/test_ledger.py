import pytest

from app.ledger import GENESIS_HASH, Ledger, canonical, compute_hash

TRADE = {"seller": "A", "buyer": "C", "kwh": 0.5, "price": 10.0}


@pytest.fixture
def ledger():
    led = Ledger()
    for i in range(5):
        led.append(interval=i, trade={**TRADE, "kwh": 0.5 + i}, ts=1000.0 + i)
    return led


def rehash_all(led):
    """What a smart attacker does: fix every link and hash after editing a block."""
    prev = GENESIS_HASH
    rows = led._db.execute("SELECT idx, ts, interval, payload FROM ledger ORDER BY idx").fetchall()
    for idx, ts, interval, payload in rows:
        h = compute_hash(idx, ts, interval, payload, prev)
        led._db.execute("UPDATE ledger SET prev_hash=?, hash=? WHERE idx=?", (prev, h, idx))
        prev = h
    led._db.commit()


def test_empty_ledger_is_valid():
    led = Ledger()
    assert led.verify()["valid"] is True
    assert led.head() == GENESIS_HASH


def test_blocks_are_linked(ledger):
    b = ledger.blocks()
    assert b[0]["prev_hash"] == GENESIS_HASH
    for prev, cur in zip(b, b[1:]):
        assert cur["prev_hash"] == prev["hash"]


def test_fresh_chain_verifies(ledger):
    r = ledger.verify()
    assert r["valid"] is True and r["blocks"] == 5


def test_same_input_same_hash():
    a, b = Ledger(), Ledger()
    assert a.append(0, TRADE, ts=5.0)["hash"] == b.append(0, TRADE, ts=5.0)["hash"]


def test_canonical_ignores_key_order_and_float_noise():
    assert canonical({"a": 1, "b": 2}) == canonical({"b": 2, "a": 1})
    assert canonical({"x": 0.1 + 0.2}) == canonical({"x": 0.3})


def test_edit_is_detected_at_the_right_block(ledger):
    ledger.tamper_for_demo(2, kwh=99.0)
    r = ledger.verify()
    assert r["valid"] is False and r["broken_at"] == 2


def test_edit_plus_rehash_of_one_block_breaks_next_link(ledger):
    ledger.tamper_for_demo(2, kwh=99.0)
    ts, interval, payload, prev = ledger._db.execute(
        "SELECT ts, interval, payload, prev_hash FROM ledger WHERE idx=2").fetchone()
    ledger._db.execute("UPDATE ledger SET hash=? WHERE idx=2",
                       (compute_hash(2, ts, interval, payload, prev),))
    r = ledger.verify()
    assert r["valid"] is False and r["broken_at"] == 3


def test_full_rewrite_passes_plain_verify_but_not_anchor(ledger):
    anchor = ledger.head()                 # saved BEFORE the attack
    ledger.tamper_for_demo(2, kwh=99.0)
    rehash_all(ledger)
    assert ledger.verify()["valid"] is True                        # weakness of a plain hash chain
    assert ledger.verify(expected_head=anchor)["valid"] is False   # fix: external anchor


def test_deleted_block_is_detected(ledger):
    ledger._db.execute("DELETE FROM ledger WHERE idx=2")
    r = ledger.verify()
    assert r["valid"] is False and r["broken_at"] == 2


def test_balances_are_derived_and_balanced():
    led = Ledger()
    led.append(0, {"seller": "A", "buyer": "C", "kwh": 2.0, "price": 10.0})
    led.append(1, {"seller": "B", "buyer": "C", "kwh": 1.0, "price": 8.0})
    b = led.balances()
    assert b["A"]["earned"] == 20.0 and b["B"]["earned"] == 8.0
    assert b["C"]["spent"] == 28.0 and b["C"]["kwh_bought"] == 3.0
    assert sum(a["net"] for a in b.values()) == pytest.approx(0.0)


def test_chain_survives_reopening_file(tmp_path):
    path = str(tmp_path / "l.db")
    led = Ledger(path)
    led.append(0, TRADE, ts=1.0)
    head = led.head()
    led.close()
    again = Ledger(path)
    assert again.head() == head and again.verify()["valid"] is True