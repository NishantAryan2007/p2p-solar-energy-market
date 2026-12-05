"""Does forecast quality change what a neighbourhood pays? (Layer 3c experiment)

Each strategy places its orders from a forecast of every house's net energy. The auction
clears, then the ACTUAL readings decide the imbalance (see app/settlement.py). Strategies:
  grid_only            no peer-to-peer trading
  perfect_foresight    orders from the actual values (upper bound)
  persistence, climatology, scaled_persistence, lightgbm   orders from that solar forecast
The load forecast is the same for every forecast strategy (the noiseless daily profile), so
differences between them come from the solar forecast alone.

Solar output is real: Plant 1's capacity factor times each house's panel size. Load is simulated.
Test days are scored with the rolling windows of app/forecast/evaluate.py.
"""

from __future__ import annotations

from collections import defaultdict

import numpy as np
import pandas as pd

from app import settlement, sim
from app.forecast.evaluate import fold_splits, forecast_all
from app.forecast.features import slot_of

DT = sim.INTERVAL_H  # hours per interval: kW -> kWh
FORECASTERS = ("persistence", "climatology", "scaled_persistence", "lightgbm")
STRATEGIES = ("grid_only", "perfect_foresight", *FORECASTERS)

# Three prosumers and five consumers. Consumers have a high base load (daytime cooling),
# which gives the market some midday demand. An assumption, stated in the README.
DEMO_HOUSES = sim.DEFAULT_HOUSES
LARGE_HOUSES = (
    sim.House("P1", pv_kw=5.0, base_kw=0.3, morning_kw=0.8, evening_kw=1.5),
    sim.House("P2", pv_kw=3.0, base_kw=0.4, morning_kw=1.0, evening_kw=2.0),
    sim.House("P3", pv_kw=4.0, base_kw=0.3, morning_kw=0.9, evening_kw=1.8),
    sim.House("C1", pv_kw=0.0, base_kw=0.9, morning_kw=1.0, evening_kw=2.0),
    sim.House("C2", pv_kw=0.0, base_kw=1.1, morning_kw=1.2, evening_kw=2.4),
    sim.House("C3", pv_kw=0.0, base_kw=0.8, morning_kw=0.9, evening_kw=1.8),
    sim.House("C4", pv_kw=0.0, base_kw=1.0, morning_kw=1.0, evening_kw=2.2),
    sim.House("C5", pv_kw=0.0, base_kw=1.2, morning_kw=1.1, evening_kw=2.5),
)


def _load_arrays(
    df: pd.DataFrame, houses: tuple[sim.House, ...], seed: int
) -> tuple[list[np.ndarray], list[np.ndarray]]:
    """Per house: actual load (kWh, noisy, different every day) and expected load (kWh)."""
    day = np.asarray((df.index.normalize() - df.index[0].normalize()).days)
    slot = slot_of(df.index)
    actual, expected = [], []
    for hi, house in enumerate(houses):
        per_day = [
            sim.load_kw(house, np.random.default_rng([seed, d, hi])) * DT
            for d in range(int(day.max()) + 1)
        ]
        actual.append(np.array([per_day[d][s] for d, s in zip(day, slot, strict=True)]))
        expected.append(sim.load_profile_kw(house)[slot] * DT)
    return actual, expected


def run_experiment(
    df: pd.DataFrame,
    houses: tuple[sim.House, ...] = LARGE_HOUSES,
    horizons: tuple[int, ...] = (1, 2, 4),
    n_folds: int = 3,
    test_days: int = 5,
    margins: dict[str, float] | None = None,
    seed: int = 7,
) -> pd.DataFrame:
    """One row per (horizon, strategy), pooled over the test windows.

    Columns: cost (community total), saving_pct vs grid_only, capture_pct (share of the
    perfect-foresight saving achieved), regret (cost above perfect foresight), p2p_kwh,
    forecast_mae_kwh (per house and interval), fold_regret (regret in each test window).
    """
    cf = df["capacity_factor"].to_numpy()
    load_actual, load_expected = _load_arrays(df, houses, seed)
    folds = fold_splits(df, n_folds, test_days)

    cost: dict[tuple[int, str], list[float]] = defaultdict(lambda: [0.0] * n_folds)
    p2p: dict[tuple[int, str], float] = defaultdict(float)
    abs_err: dict[tuple[int, str], float] = defaultdict(float)
    n_house_intervals: dict[int, int] = defaultdict(int)

    for k, (train_df, test_df) in enumerate(folds):
        for h in horizons:
            fc = forecast_all(df, train_df, h)
            idx = test_df.index
            ok = df.loc[idx, "capacity_factor"].notna()
            for series in fc.values():
                ok &= series.loc[idx].notna()  # same intervals for every strategy
            fc_arr = {name: series.to_numpy() for name, series in fc.items()}

            for j in df.index.get_indexer(idx[ok]):
                actual = {
                    hs.id: cf[j] * hs.pv_kw * DT - load_actual[i][j] for i, hs in enumerate(houses)
                }
                n_house_intervals[h] += len(houses)
                cost[(h, "grid_only")][k] += sum(settlement.grid_only_cost(actual).values())

                s = settlement.settle_interval(actual, actual, margins)
                cost[(h, "perfect_foresight")][k] += sum(s.cost.values())
                p2p[(h, "perfect_foresight")] += s.p2p_kwh

                for name in FORECASTERS:
                    forecast = {
                        hs.id: fc_arr[name][j] * hs.pv_kw * DT - load_expected[i][j]
                        for i, hs in enumerate(houses)
                    }
                    s = settlement.settle_interval(forecast, actual, margins)
                    cost[(h, name)][k] += sum(s.cost.values())
                    p2p[(h, name)] += s.p2p_kwh
                    abs_err[(h, name)] += sum(abs(actual[x] - forecast[x]) for x in actual)

    rows = []
    for h in horizons:
        grid = sum(cost[(h, "grid_only")])
        perfect_folds = cost[(h, "perfect_foresight")]
        perfect = sum(perfect_folds)
        for name in STRATEGIES:
            total = sum(cost[(h, name)])
            folds_regret = [c - p for c, p in zip(cost[(h, name)], perfect_folds, strict=True)]
            rows.append(
                {
                    "horizon_min": 15 * h,
                    "strategy": name,
                    "cost": total,
                    "saving_pct": 100 * (grid - total) / grid if grid else float("nan"),
                    "capture_pct": (
                        100 * (grid - total) / (grid - perfect) if grid != perfect else float("nan")
                    ),
                    "regret": total - perfect,
                    "p2p_kwh": 0.0 if name == "grid_only" else p2p[(h, name)],
                    "forecast_mae_kwh": (
                        abs_err[(h, name)] / n_house_intervals[h] if name in FORECASTERS else 0.0
                    ),
                    "fold_regret": " / ".join(f"{r:.1f}" for r in folds_regret),
                }
            )
    return pd.DataFrame(rows)


def headline(table: pd.DataFrame) -> pd.DataFrame:
    """Per horizon: LightGBM vs the best simple forecast, by regret over perfect foresight."""
    out = []
    for h, grp in table.groupby("horizon_min"):
        simple = grp[grp["strategy"].isin(["persistence", "climatology", "scaled_persistence"])]
        best = simple.sort_values("regret").iloc[0]
        model = grp[grp["strategy"] == "lightgbm"].iloc[0]
        out.append(
            {
                "horizon_min": h,
                "best_simple": best["strategy"],
                "simple_regret": best["regret"],
                "lightgbm_regret": model["regret"],
                "regret_reduction_pct": (
                    100 * (best["regret"] - model["regret"]) / best["regret"]
                    if best["regret"]
                    else float("nan")
                ),
            }
        )
    return pd.DataFrame(out)
