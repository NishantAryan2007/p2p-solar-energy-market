"""LightGBM forecaster: one model per forecast horizon.

Hyperparameters are fixed up front, on purpose. With only a few weeks of data, tuning them
on the test days would quietly overfit the evaluation.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

from app.forecast.features import CLIM_MIN, FEATURE_COLUMNS, build_features, daily_profile

PARAMS = {
    "objective": "l1",  # market cost is linear in kWh error, so optimise MAE
    "learning_rate": 0.05,
    "num_leaves": 8,
    "min_data_in_leaf": 20,
    "feature_fraction": 0.8,
    "bagging_fraction": 0.8,
    "bagging_freq": 1,
    "lambda_l2": 1.0,
    "seed": 42,
    "deterministic": True,
    "force_row_wise": True,
    "num_threads": 1,
    "verbosity": -1,
}
N_ROUNDS = 200


@dataclass
class Forecaster:
    horizon: int  # steps ahead (1 step = 15 minutes)
    profile: np.ndarray  # mean capacity factor per time-of-day slot (training days)
    booster: lgb.Booster

    def predict(self, df: pd.DataFrame) -> pd.Series:
        """Forecast capacity factor for every row of df, using data from `horizon` steps earlier."""
        X = build_features(df, self.horizon, self.profile)
        pred = pd.Series(self.booster.predict(X[FEATURE_COLUMNS]), index=df.index)
        pred[X["clim_target"] <= CLIM_MIN] = 0.0  # night
        return pred.clip(0.0, 1.0)

    def save(self, folder: Path | str) -> None:
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        self.booster.save_model(str(folder / f"lgbm_h{self.horizon}.txt"))
        meta = {"horizon": self.horizon, "profile": [float(v) for v in self.profile]}
        (folder / f"meta_h{self.horizon}.json").write_text(json.dumps(meta))

    @classmethod
    def load(cls, folder: Path | str, horizon: int) -> Forecaster:
        folder = Path(folder)
        meta = json.loads((folder / f"meta_h{horizon}.json").read_text())
        booster = lgb.Booster(model_file=str(folder / f"lgbm_h{horizon}.txt"))
        return cls(meta["horizon"], np.array(meta["profile"]), booster)


def train(df_train: pd.DataFrame, horizon: int, rounds: int = N_ROUNDS) -> Forecaster:
    profile = daily_profile(df_train["capacity_factor"])
    X = build_features(df_train, horizon, profile)
    y = df_train["capacity_factor"]
    keep = y.notna() & (X["clim_target"] > CLIM_MIN)  # night is trivially zero: not worth learning
    data = lgb.Dataset(X.loc[keep, FEATURE_COLUMNS], label=y[keep])
    booster = lgb.train(PARAMS, data, num_boost_round=rounds)
    return Forecaster(horizon, profile, booster)
