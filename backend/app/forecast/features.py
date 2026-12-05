"""Leak-free features for forecasting capacity factor `horizon` steps ahead.

Every row is indexed by the TARGET time t. A feature may only use information that
exists at the issue time s = t - horizon, or deterministic facts about t (its time of day).
The series must be on the complete 15-minute grid from load_plant1(), so shifting by
rows equals shifting by time.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from app.forecast.data import INTERVALS_PER_DAY

CLIM_MIN = 0.02  # mean capacity factor below this at a time of day means "night"
LAGS = (0, 1, 2, 4)  # extra lags of capacity factor, counted back from the issue time

FEATURE_COLUMNS = [
    *(f"cf_lag{k}" for k in LAGS),
    "cf_mean_1h",
    "irr_lag0",
    "irr_lag1",
    "module_temp_lag0",
    "ambient_temp_lag0",
    "tod",
    "clim_target",
    "ratio_lag0",
    "scaled_persistence",
]


def slot_of(index: pd.DatetimeIndex) -> np.ndarray:
    """Time of day as an integer 0..95 (15-minute slot)."""
    return np.asarray(index.hour * 4 + index.minute // 15)


def daily_profile(train_cf: pd.Series) -> np.ndarray:
    """Mean capacity factor per time-of-day slot, from training days only."""
    by_slot = train_cf.groupby(slot_of(train_cf.index)).mean()
    return by_slot.reindex(range(INTERVALS_PER_DAY)).fillna(0.0).to_numpy()


def build_features(df: pd.DataFrame, horizon: int, profile: np.ndarray) -> pd.DataFrame:
    """Feature table for forecasting `horizon` steps ahead, one row per target time."""
    cf = df["capacity_factor"]
    slot = slot_of(df.index)
    clim_target = pd.Series(profile[slot], index=df.index)
    clim_issue = pd.Series(profile[(slot - horizon) % INTERVALS_PER_DAY], index=df.index)

    X = pd.DataFrame(index=df.index)
    for k in LAGS:
        X[f"cf_lag{k}"] = cf.shift(horizon + k)
    X["cf_mean_1h"] = cf.rolling(4, min_periods=2).mean().shift(horizon)
    X["irr_lag0"] = df["irradiation"].shift(horizon)
    X["irr_lag1"] = df["irradiation"].shift(horizon + 1)
    X["module_temp_lag0"] = df["module_temp_c"].shift(horizon)
    X["ambient_temp_lag0"] = df["ambient_temp_c"].shift(horizon)
    X["tod"] = slot / 4.0  # hours, known in advance for any target time
    X["clim_target"] = clim_target
    # How the last observation compares with what is typical for that hour
    X["ratio_lag0"] = (X["cf_lag0"] / clim_issue).where(clim_issue > CLIM_MIN).clip(0.0, 3.0)
    X["scaled_persistence"] = X["ratio_lag0"] * clim_target
    return X[FEATURE_COLUMNS]
