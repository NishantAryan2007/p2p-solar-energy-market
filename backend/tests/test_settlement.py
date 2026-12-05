import pytest

from app import market, settlement

F, R = market.FEED_IN, market.RETAIL  # 5 and 15
M = {"S": 3.0, "B": 2.0}  # ask 8, bid 13 -> clearing price 10.5
PRICE = 10.5


def settle(forecast, actual):
    return settlement.settle_interval(forecast, actual, margins=M)


def test_perfect_forecast_matches_the_plain_auction():
    # seller has +2, buyer needs 1: 1 kWh trades, seller exports the other 1 kWh
    s = settle({"S": 2.0, "B": -1.0}, {"S": 2.0, "B": -1.0})
    assert s.price == PRICE
    assert s.cost["S"] == pytest.approx(-PRICE - 1.0 * F)
    assert s.cost["B"] == pytest.approx(PRICE)


def test_over_promising_seller_buys_the_shortfall_at_retail():
    # promised 1 kWh but only has 0.5 kWh: must import 0.5 kWh at retail
    s = settle({"S": 2.0, "B": -1.0}, {"S": 0.5, "B": -1.0})
    assert s.grid_kwh["S"] == pytest.approx(-0.5)
    assert s.cost["S"] == pytest.approx(-PRICE + 0.5 * R)


def test_under_promising_seller_exports_the_extra_at_feed_in():
    # forecast +1 (sells 1) but really has +3: the extra 2 kWh earns only feed-in
    s = settle({"S": 1.0, "B": -1.0}, {"S": 3.0, "B": -1.0})
    assert s.cost["S"] == pytest.approx(-PRICE - 2.0 * F)


def test_buyer_needing_more_than_forecast_imports_the_rest():
    s = settle({"S": 2.0, "B": -1.0}, {"S": 2.0, "B": -1.5})
    assert s.grid_kwh["B"] == pytest.approx(-0.5)
    assert s.cost["B"] == pytest.approx(PRICE + 0.5 * R)


def test_committed_positions_balance_to_zero():
    forecast = {"S": 2.0, "B": -1.0, "X": -0.5, "Y": 0.4}
    s = settle(forecast, {"S": 1.0, "B": -2.0, "X": 0.0, "Y": 1.0})
    assert sum(s.position_kwh.values()) == pytest.approx(0.0)


def test_no_trade_means_each_house_deals_only_with_the_grid():
    s = settle({"S": 1.0, "B": 1.0}, {"S": 1.0, "B": -1.0})  # nobody forecasts a need
    assert s.price is None and s.p2p_kwh == 0
    assert s.cost == settlement.grid_only_cost({"S": 1.0, "B": -1.0})


def test_perfect_foresight_never_costs_more_than_grid_only():
    actual = {"S": 2.0, "B": -1.0, "Z": -0.3}
    perfect = sum(settle(actual, actual).cost.values())
    assert perfect <= sum(settlement.grid_only_cost(actual).values())


def test_grid_only_cost_uses_retail_for_imports_and_feed_in_for_exports():
    cost = settlement.grid_only_cost({"S": 2.0, "B": -1.0})
    assert cost == {"S": pytest.approx(-2.0 * F), "B": pytest.approx(1.0 * R)}
