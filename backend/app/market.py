EPS = 1e-9
RETAIL = 15.0     # price to buy from the main grid
FEED_IN = 5.0     # price the grid pays for exported energy


def orders_from_net(net_kwh, retail=RETAIL, feed_in=FEED_IN, margins=None):
    """net > 0 -> ASK (sell) at feed_in + margin
    net < 0 -> BID (buy)  at retail - margin
    margins = optional {house_id: margin}; bigger margin = more eager trader.
    Returns (bids, asks); each order is (house_id, kwh, price)."""
    margins = margins or {}
    bids, asks = [], []
    for house, net in net_kwh.items():
        m = margins.get(house, 2.0)
        if net > EPS:
            asks.append((house, net, feed_in + m))
        elif net < -EPS:
            bids.append((house, -net, retail - m))
    return bids, asks


def clear_interval(bids, asks, retail=RETAIL, feed_in=FEED_IN):
    """Run one auction. List order = arrival order (FCFS tie-break).
    Returns {"price", "trades", "grid", "p2p_kwh"}."""
    # A rational house never bids above retail or asks below feed-in
    bids = [(h, q, min(p, retail)) for h, q, p in bids]
    asks = [(h, q, max(p, feed_in)) for h, q, p in asks]

    # sorted() is stable, so equal prices keep arrival order (FCFS)
    bids = sorted(bids, key=lambda o: -o[2])   # highest bid first
    asks = sorted(asks, key=lambda o: o[2])    # lowest ask first

    buy_left = {h: q for h, q, _ in bids}
    sell_left = {h: q for h, q, _ in asks}
    matches = []                               # (buyer, seller, kwh)
    last_bid = last_ask = None

    i = j = 0
    while i < len(bids) and j < len(asks):
        b_house, _, b_price = bids[i]
        s_house, _, s_price = asks[j]
        if b_price < s_price:                  # no more profitable trades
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

    price = None
    if matches:
        price = (last_bid + last_ask) / 2      # one price for everyone this interval

    trades = [{"seller": s, "buyer": b, "kwh": k, "price": price} for b, s, k in matches]

    grid = {}
    for h, left in buy_left.items():
        grid[h] = {"import_kwh": max(left, 0.0), "export_kwh": 0.0}
    for h, left in sell_left.items():
        grid[h] = {"import_kwh": 0.0, "export_kwh": max(left, 0.0)}

    return {"price": price, "trades": trades, "grid": grid,
            "p2p_kwh": sum(t["kwh"] for t in trades)}