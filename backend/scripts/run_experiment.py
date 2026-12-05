"""Compare forecast-driven trading strategies on days the models never trained on.

Run from backend/ with the venv active:
    python -m scripts.run_experiment
    python -m scripts.run_experiment --neighborhood demo     # the 3 houses of the live demo
"""

from __future__ import annotations

import argparse
from pathlib import Path

from app.forecast.data import DEFAULT_RAW_DIR, load_plant1
from app.forecast.experiment import DEMO_HOUSES, LARGE_HOUSES, headline, run_experiment


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", default=str(DEFAULT_RAW_DIR))
    parser.add_argument("--neighborhood", choices=["large", "demo"], default="large")
    parser.add_argument("--folds", type=int, default=3)
    parser.add_argument("--test-days", type=int, default=5, help="days per test window")
    args = parser.parse_args(argv)

    houses = LARGE_HOUSES if args.neighborhood == "large" else DEMO_HOUSES
    df = load_plant1(args.raw_dir)
    table = run_experiment(df, houses, n_folds=args.folds, test_days=args.test_days)

    n_pv = sum(1 for h in houses if h.pv_kw > 0)
    print(f"Neighborhood: {len(houses)} houses ({n_pv} with solar). Real solar, simulated load.")
    print(f"{args.folds} test windows of {args.test_days} days; costs are summed over all of them.")
    print("cost in currency units; regret = cost above perfect foresight; MAE in kWh per house.\n")
    print(table.to_string(index=False, float_format=lambda v: f"{v:.2f}"))

    print("\nLightGBM vs the best simple forecast (regret over perfect foresight):")
    print(headline(table).to_string(index=False, float_format=lambda v: f"{v:.2f}"))

    Path("outputs").mkdir(exist_ok=True)
    table.to_csv("outputs/experiment.csv", index=False)
    print("\nSaved outputs/experiment.csv")


if __name__ == "__main__":
    main()
