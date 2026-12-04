"""Print a data summary and baseline scores for Plant 1.

Run from backend/ with the venv active:  python -m scripts.baselines
"""

from __future__ import annotations

import argparse

from app.forecast.baselines import run_baselines
from app.forecast.data import DEFAULT_RAW_DIR, INTERVALS_PER_DAY, load_plant1


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", default=str(DEFAULT_RAW_DIR))
    parser.add_argument("--test-days", type=int, default=7)
    args = parser.parse_args(argv)

    df = load_plant1(args.raw_dir)
    days = len(df) // INTERVALS_PER_DAY
    print(f"Days: {days}  ({df.index[0]} -> {df.index[-1]})")
    missing_gen = df["capacity_factor"].isna().sum()
    missing_weather = df["irradiation"].isna().sum()
    print(
        f"Intervals: {len(df)}  missing generation: {missing_gen}"
        f"  missing weather: {missing_weather}"
    )
    print(
        f"Inverters: {df.attrs['n_inverters_total']}"
        f"  rated (peak mean per inverter): {df.attrs['rated_kw_per_inverter']:.1f} kW"
    )
    print(f"Peak capacity factor: {df['capacity_factor'].max():.2f}\n")

    print(
        f"Baselines on the last {args.test_days} days "
        "(MAE/RMSE in % of capacity; day_* = daylight intervals only):"
    )
    table = run_baselines(df, test_days=args.test_days)
    print(table.to_string(index=False, float_format=lambda v: f"{v:.2f}"))


if __name__ == "__main__":
    main()
