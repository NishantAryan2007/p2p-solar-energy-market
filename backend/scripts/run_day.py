"""Run a full simulated day through the market and compare with grid-only.
python -m scripts.run_day
python -m scripts.run_day --seed 7
"""

import argparse

from app import market, sim

# More eager (bigger margin) traders accept worse prices to get matched
MARGINS = {"A": 1.0, "B": 3.0, "C": 2.0}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    data = sim.simulate_day(seed=args.seed)
    houses = list(data)
    cost_p2p = {h: 0.0 for h in houses}  # positive = spent, negative = earned
    cost_grid = {h: 0.0 for h in houses}
    p2p_kwh = total_import = total_export = 0.0
    trade_count = 0

    for i in range(sim.STEPS_PER_DAY):
        net = {h: float(data[h]["net_kwh"][i]) for h in houses}
        bids, asks = market.orders_from_net(net, margins=MARGINS)
        r = market.clear_interval(bids, asks)

        for t in r["trades"]:
            cost_p2p[t["buyer"]] += t["kwh"] * t["price"]
            cost_p2p[t["seller"]] -= t["kwh"] * t["price"]
        for h, g in r["grid"].items():
            cost_p2p[h] += g["import_kwh"] * market.RETAIL - g["export_kwh"] * market.FEED_IN
            total_import += g["import_kwh"]
            total_export += g["export_kwh"]
        for h, n in net.items():
            cost_grid[h] += -n * market.FEED_IN if n > 0 else -n * market.RETAIL

        p2p_kwh += r["p2p_kwh"]
        trade_count += len(r["trades"])

    print(f"Seed {args.seed}: {trade_count} trades, {p2p_kwh:.2f} kWh traded peer-to-peer")
    print(f"Grid import {total_import:.2f} kWh, grid export {total_export:.2f} kWh\n")
    print("House  grid-only cost   with P2P cost   saving")
    for h in houses:
        saving = cost_grid[h] - cost_p2p[h]
        print(f"{h:>5}  {cost_grid[h]:>14.2f}  {cost_p2p[h]:>14.2f}  {saving:>8.2f}")
    print(
        f"{'ALL':>5}  {sum(cost_grid.values()):>14.2f}  {sum(cost_p2p.values()):>14.2f}  "
        f"{sum(cost_grid.values()) - sum(cost_p2p.values()):>8.2f}"
    )


if __name__ == "__main__":
    main()
