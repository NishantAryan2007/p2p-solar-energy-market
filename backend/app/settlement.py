"""Settlement: what each house really pays or earns once actual meter readings are known.

Orders are placed from FORECASTS, committed before the interval. The auction clears on those
orders and fixes each house's committed peer-to-peer position. Afterwards the ACTUAL net
energy decides what physically flows to or from the main grid:

    grid = actual_net - committed_position        (+ export, - import)

A house that over-promised must import the shortfall at the retail price. A house that
under-promised exports the extra at the feed-in price. Cost is positive when a house pays.
"""

from dataclasses import dataclass

from app import market


@dataclass(frozen=True)
class Settlement:
    price: float | None  # clearing price of the interval (None if nothing traded)
    p2p_kwh: float  # energy traded peer to peer
    position_kwh: dict[str, float]  # committed P2P position per house (+ sold, - bought)
    grid_kwh: dict[str, float]  # physical grid exchange per house (+ export, - import)
    cost: dict[str, float]  # net cost per house (+ paid, - earned)


def _grid_cost(grid_kwh: float, retail: float, feed_in: float) -> float:
    """Importing costs retail, exporting earns feed-in."""
    return -grid_kwh * feed_in if grid_kwh > 0 else -grid_kwh * retail


def grid_only_cost(
    actual_net: dict[str, float], retail: float = market.RETAIL, feed_in: float = market.FEED_IN
) -> dict[str, float]:
    """Baseline with no peer-to-peer market: every house trades only with the grid."""
    return {h: _grid_cost(a, retail, feed_in) for h, a in actual_net.items()}


def settle_interval(
    forecast_net: dict[str, float],
    actual_net: dict[str, float],
    margins: dict[str, float] | None = None,
    retail: float = market.RETAIL,
    feed_in: float = market.FEED_IN,
) -> Settlement:
    """Clear the auction on forecast_net, then settle against actual_net (both in kWh)."""
    bids, asks = market.orders_from_net(forecast_net, retail, feed_in, margins)
    result = market.clear_interval(bids, asks, retail, feed_in)

    position = dict.fromkeys(actual_net, 0.0)
    for trade in result["trades"]:
        position[trade["seller"]] += trade["kwh"]
        position[trade["buyer"]] -= trade["kwh"]

    price = result["price"]
    grid = {h: actual_net[h] - position[h] for h in actual_net}
    cost = {
        h: -position[h] * (price or 0.0) + _grid_cost(grid[h], retail, feed_in) for h in actual_net
    }
    return Settlement(price, result["p2p_kwh"], position, grid, cost)
