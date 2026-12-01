import pytest

from app import market

# The worked example from our discussion (retail 15, feed-in 5)
ASKS = [("A", 2.0, 6.0), ("B", 1.0, 9.0)]
BIDS = [("C", 1.5, 14.0), ("D", 1.0, 8.0)]


def test_worked_example():
    r = market.clear_interval(BIDS, ASKS)
    assert r["price"] == 7.0
    assert r["p2p_kwh"] == pytest.approx(2.0)
    assert r["grid"]["D"]["import_kwh"] == pytest.approx(0.5)
    assert r["grid"]["B"]["export_kwh"] == pytest.approx(1.0)
    assert r["grid"]["A"]["export_kwh"] == pytest.approx(0.0)


def test_check_question_d_bids_5():
    r = market.clear_interval([("C", 1.5, 14.0), ("D", 1.0, 5.0)], ASKS)
    assert r["price"] == 10.0
    assert r["p2p_kwh"] == pytest.approx(1.5)
    assert r["grid"]["D"]["import_kwh"] == pytest.approx(1.0)


def test_no_trade_when_bid_below_ask():
    r = market.clear_interval([("C", 1.0, 7.0)], [("A", 1.0, 9.0)])
    assert r["trades"] == [] and r["price"] is None
    assert r["grid"]["C"]["import_kwh"] == pytest.approx(1.0)


def test_empty_sides():
    assert market.clear_interval([], ASKS)["p2p_kwh"] == 0
    assert market.clear_interval(BIDS, [])["p2p_kwh"] == 0


def test_all_trades_share_one_price():
    r = market.clear_interval(BIDS, ASKS)
    assert len({t["price"] for t in r["trades"]}) == 1


def test_price_between_last_matched_ask_and_bid():
    # last matched pair is bid 8, ask 6, so every matched party is satisfied
    r = market.clear_interval(BIDS, ASKS)
    assert 6.0 <= r["price"] <= 8.0


def test_fcfs_tie_break():
    # equal bids: first to arrive (C) is served first
    bids = [("C", 1.0, 12.0), ("D", 1.0, 12.0)]
    r = market.clear_interval(bids, [("A", 1.0, 6.0)])
    assert [t["buyer"] for t in r["trades"]] == ["C"]
    assert r["grid"]["D"]["import_kwh"] == pytest.approx(1.0)


def test_energy_is_conserved():
    r = market.clear_interval(BIDS, ASKS)
    bought = sum(t["kwh"] for t in r["trades"] if t["buyer"] == "C")
    assert bought + r["grid"]["C"]["import_kwh"] == pytest.approx(1.5)
    sold = sum(t["kwh"] for t in r["trades"] if t["seller"] == "A")
    assert sold + r["grid"]["A"]["export_kwh"] == pytest.approx(2.0)


def test_bids_above_retail_are_capped():
    r = market.clear_interval([("C", 1.0, 99.0)], [("A", 1.0, 6.0)])
    assert r["price"] == (15.0 + 6.0) / 2


def test_orders_from_net():
    bids, asks = market.orders_from_net({"A": 1.0, "C": -0.5, "B": 0.0})
    assert asks == [("A", 1.0, 7.0)]
    assert bids == [("C", 0.5, 13.0)]
