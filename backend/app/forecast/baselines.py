"""Baseline solar forecasters and their evaluation.

All forecasts are aligned to the TARGET time: forecast[t] is what we would have
predicted for time t using only information available `horizon` steps earlier.
Series must be on the complete 15-minute grid from load_plant1(), so shifting
by rows equals shifting by time.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from app.forecast.data import DAYLIGHT_IRRADIATION, INTERVALS_PER_DAY, split_by_day


def persistence(cf: pd.Series, horizon: int) -> pd.Series:
    """Forecast for t = the value observed at t - horizon."""
    return cf.shift(horizon)


def same_time_yesterday(cf: pd.Series) -> pd.Series:
    """Forecast for t = the value observed at the same time one day earlier."""
    return cf.shift(INTERVALS_PER_DAY)


def climatology(train_cf: pd.Series, index: pd.DatetimeIndex) -> pd.Series:
    """Forecast for t = mean of training-day values at that time of day."""
    profile = train_cf.groupby(train_cf.index.time).mean()
    return pd.Series([profile.get(t, np.nan) for t in index.time], index=index)


def score(
    actual: pd.Series, forecast: pd.Series, mask: pd.Series | None = None
) -> dict:
    """MAE and RMSE in percentage points of capacity, over valid (non-NaN) rows."""
    valid = actual.notna() & forecast.notna()
    if mask is not None:
        valid &= mask
    err = (actual - forecast)[valid]
    if err.empty:
        return {"mae": float("nan"), "rmse": float("nan"), "n": 0}
    return {
        "mae": 100 * float(err.abs().mean()),
        "rmse": 100 * float(np.sqrt((err**2).mean())),
        "n": int(valid.sum()),
    }


def run_baselines(
    df: pd.DataFrame, test_days: int = 7, horizons: tuple[int, ...] = (1, 2, 4)
) -> pd.DataFrame:
    """Score every baseline on the held-out last `test_days` days.

    Forecasts are built on the full series and then sliced to the test days,
    so the first test day can still look back at the day before it.
    Daylight = observed irradiation above DAYLIGHT_IRRADIATION.
    """
    train, test = split_by_day(df, test_days)
    cf = df["capacity_factor"]
    daylight = (test["irradiation"] > DAYLIGHT_IRRADIATION).fillna(False)
    actual = test["capacity_factor"]

    candidates: list[tuple[str, str, pd.Series]] = []
    for h in horizons:
        candidates.append(
            ("persistence", f"{15 * h} min", persistence(cf, h).loc[test.index])
        )
    candidates.append(
        ("same_time_yesterday", "any", same_time_yesterday(cf).loc[test.index])
    )
    candidates.append(
        ("climatology", "any", climatology(train["capacity_factor"], test.index))
    )

    rows = []
    for name, horizon, forecast in candidates:
        day = score(actual, forecast, daylight)
        everything = score(actual, forecast)
        rows.append(
            {
                "baseline": name,
                "horizon": horizon,
                "day_mae": day["mae"],
                "day_rmse": day["rmse"],
                "all_mae": everything["mae"],
                "n_day": day["n"],
            }
        )
    return pd.DataFrame(rows)
