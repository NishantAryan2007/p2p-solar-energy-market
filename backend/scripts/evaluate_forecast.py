"""Evaluate the forecasters on Plant 1 with rolling test windows.

Run from backend/ with the venv active:
    python -m scripts.evaluate_forecast
    python -m scripts.evaluate_forecast --save-dir models   # also train + save for the simulation
"""

from __future__ import annotations

import argparse
from pathlib import Path

from app.forecast.data import DEFAULT_RAW_DIR, load_plant1, split_by_day
from app.forecast.evaluate import evaluate, improvement_over_best_baseline
from app.forecast.models import train

HORIZONS = (1, 2, 4)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", default=str(DEFAULT_RAW_DIR))
    parser.add_argument("--folds", type=int, default=3)
    parser.add_argument("--test-days", type=int, default=5, help="days per test window")
    parser.add_argument(
        "--save-dir", default=None, help="train on all but the last 7 days and save"
    )
    args = parser.parse_args(argv)

    df = load_plant1(args.raw_dir)
    table = evaluate(df, HORIZONS, args.folds, args.test_days)
    print(f"Rolling evaluation: {args.folds} test windows of {args.test_days} days each.")
    print("MAE/RMSE in % of plant capacity, daylight intervals only, same rows for every method.\n")
    print(table.to_string(index=False, float_format=lambda v: f"{v:.2f}"))

    print("\nLightGBM vs the best simple baseline:")
    print(
        improvement_over_best_baseline(table).to_string(
            index=False, float_format=lambda v: f"{v:.2f}"
        )
    )

    Path("outputs").mkdir(exist_ok=True)
    table.to_csv("outputs/forecast_eval.csv", index=False)
    print("\nSaved outputs/forecast_eval.csv")

    if args.save_dir:
        train_df, _ = split_by_day(df, test_days=7)
        for h in HORIZONS:
            train(train_df, h).save(args.save_dir)
        print(f"Saved models for horizons {HORIZONS} to {args.save_dir}/")
        print("(trained on all days except the last 7)")


if __name__ == "__main__":
    main()
