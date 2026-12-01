"""Periodic double auction with a uniform clearing price.

One call to clear_interval() = one 15-minute auction.
Prices are currency per kWh (illustrative numbers, e.g. paise or cents).
"""

from typing import Any

EPS = 1e-9
RETAIL = 15.0  # price to buy from the main grid
FEED_IN = 5.0  # price the grid pays for exported energy

Order = tuple[str, float, float]  # (house_id, kwh, price)


def orders_from_net(
    net_kwh: dict[str, float],
    retail: float = RETAIL,
    feed_in: float = FEED_IN,
    margins: dict[str, float] | None = None,
) -> tuple[list[Order], list[Order]]:
    """Turn each house's net energy into an order.

    net > 0 -> ASK (sell) at feed_in + margin
    net < 0 -> BID (buy)  at retail - margin
    margins = optional {house_id: margin}; a bigger margin means a more eager trader.
    Returns (bids, asks).
    """
    margins = margins or {}
    bids: list[Order] = []
    asks: list[Order] = []
    for house, net in net_kwh.items():
        m = margins.get(house, 2.0)
        if net > EPS:
            asks.append((house, net, feed_in + m))
        elif net < -EPS:
            bids.append((house, -net, retail - m))
    return bids, asks


def clear_interval(
    bids: list[Order],
    asks: list[Order],
    retail: float = RETAIL,
    feed_in: float = FEED_IN,
) -> dict[str, Any]:
    """Run one auction. List order = arrival order (FCFS tie-break).

    Returns {"price", "trades", "grid", "p2p_kwh"}.
    """
    # A rational house never bids above retail or asks below feed-in
    bids = [(h, q, min(p, retail)) for h, q, p in bids]
    asks = [(h, q, max(p, feed_in)) for h, q, p in asks]

    # sorted() is stable, so equal prices keep arrival order (FCFS)
    bids = sorted(bids, key=lambda o: -o[2])  # highest bid first
    asks = sorted(asks, key=lambda o: o[2])  # lowest ask first

    buy_left = {h: q for h, q, _ in bids}
    sell_left = {h: q for h, q, _ in asks}
    matches: list[tuple[str, str, float]] = []  # (buyer, seller, kwh)
    last_bid = last_ask = 0.0

    i = j = 0
    while i < len(bids) and j < len(asks):
        b_house, _, b_price = bids[i]
        s_house, _, s_price = asks[j]
        if b_price < s_price:  # no more profitable trades
            break
        kwh = min(buy_left[b_house], sell_left[s_house])
        matches.append((b_house, s_house, kwh))
        buy_left[b_house] -= kwh
        sell_left[s_house] -= kwh
        last_bid, last_ask = b_price, s_price
        if buy_left[b_house] <= EPS:
            i += 1
        if sell_left[s_house] <= EPS:
            j += 1

    price: float | None = None
    trades: list[dict[str, Any]] = []
    if matches:
        price = (last_bid + last_ask) / 2  # one price for everyone this interval
        trades = [{"seller": s, "buyer": b, "kwh": k, "price": price} for b, s, k in matches]

    grid: dict[str, dict[str, float]] = {}
    for h, left in buy_left.items():
        grid[h] = {"import_kwh": max(left, 0.0), "export_kwh": 0.0}
    for h, left in sell_left.items():
        grid[h] = {"import_kwh": 0.0, "export_kwh": max(left, 0.0)}

    return {
        "price": price,
        "trades": trades,
        "grid": grid,
        "p2p_kwh": sum(t["kwh"] for t in trades),
    }
