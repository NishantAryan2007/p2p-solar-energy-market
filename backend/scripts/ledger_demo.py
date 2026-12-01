"""Run a day, record every trade in the ledger, then tamper with it and verify.

python -m scripts.ledger_demo
"""

from pathlib import Path

from app import market, sim
from app.ledger import Ledger

MARGINS = {"A": 1.0, "B": 3.0, "C": 2.0}


def main():
    Path("outputs").mkdir(exist_ok=True)
    db_path = Path("outputs") / "ledger_demo.db"
    db_path.unlink(missing_ok=True)  # start fresh each run
    ledger = Ledger(str(db_path))

    data = sim.simulate_day(seed=42)
    for i in range(sim.STEPS_PER_DAY):
        net = {h: float(d["net_kwh"][i]) for h, d in data.items()}
        bids, asks = market.orders_from_net(net, margins=MARGINS)
        for trade in market.clear_interval(bids, asks)["trades"]:
            ledger.append(i, trade)

    print("Blocks written:", len(ledger.blocks()))
    print("Verify:", ledger.verify())
    print("Balances:")
    for house, b in ledger.balances().items():
        print(f"  {house}: {b}")

    anchor = ledger.head()
    target = len(ledger.blocks()) // 2
    print(f"\nTampering with block {target} (changing its kWh to 50)...")
    ledger.tamper_for_demo(target, kwh=50.0)
    print("Verify:", ledger.verify())
    print("Verify with saved anchor:", ledger.verify(expected_head=anchor))
    ledger.close()


if __name__ == "__main__":
    main()
