"""Rolling-origin evaluation: every method is scored on the same rows, on days it never saw.

Fold k trains on all days before its test window and is scored on the window itself, so
the evaluation uses 3 different test windows instead of one lucky split. Methods:
  persistence         value observed `horizon` steps ago
  climatology         mean for that time of day over the training days
  scaled_persistence  climatology x (last observation / climatology at that time)
  lightgbm            the trained model
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from app.forecast.baselines import persistence, score
from app.forecast.data import DAYLIGHT_IRRADIATION
from app.forecast.features import build_features, daily_profile, slot_of
from app.forecast.models import train

BASELINES = ("persistence", "climatology", "scaled_persistence")


def fold_splits(
    df: pd.DataFrame, n_folds: int = 3, test_days: int = 5
) -> list[tuple[pd.DataFrame, pd.DataFrame]]:
    """Chronological (train, test) pairs. Train always ends before its test window starts."""
    days = df.index.normalize().unique().sort_values()
    first = len(days) - n_folds * test_days
    if first < 7:
        raise ValueError("not enough days: keep at least 7 training days for the first fold")
    pairs = []
    for k in range(n_folds):
        window = days[first + k * test_days : first + (k + 1) * test_days]
        test = df[df.index.normalize().isin(window)]
        pairs.append((df[df.index < window[0]], test))
    return pairs


def forecast_all(df: pd.DataFrame, train_df: pd.DataFrame, horizon: int) -> dict[str, pd.Series]:
    profile = daily_profile(train_df["capacity_factor"])
    feats = build_features(df, horizon, profile)
    clim = pd.Series(profile[slot_of(df.index)], index=df.index)
    return {
        "persistence": persistence(df["capacity_factor"], horizon),
        "climatology": clim,
        # where the ratio is undefined (dawn), fall back to climatology
        "scaled_persistence": feats["scaled_persistence"].fillna(clim),
        "lightgbm": train(train_df, horizon).predict(df),
    }


def evaluate(
    df: pd.DataFrame,
    horizons: tuple[int, ...] = (1, 2, 4),
    n_folds: int = 3,
    test_days: int = 5,
) -> pd.DataFrame:
    """Daylight MAE/RMSE (% of capacity), pooled over folds, plus the MAE of each fold."""
    folds = fold_splits(df, n_folds, test_days)
    rows = []
    for h in horizons:
        actual_parts: list[pd.Series] = []
        pred_parts: dict[str, list[pd.Series]] = {}
        fold_ids: list[np.ndarray] = []
        for k, (train_df, test_df) in enumerate(folds):
            fc = forecast_all(df, train_df, h)
            idx = test_df.index
            daylight = (df.loc[idx, "irradiation"] > DAYLIGHT_IRRADIATION).fillna(False)
            ok = daylight & df.loc[idx, "capacity_factor"].notna()
            for series in fc.values():
                ok &= series.loc[idx].notna()  # same rows for every method
            actual_parts.append(df.loc[idx, "capacity_factor"][ok])
            for name, series in fc.items():
                pred_parts.setdefault(name, []).append(series.loc[idx][ok])
            fold_ids.append(np.full(int(ok.sum()), k))
        actual = pd.concat(actual_parts)
        folds_arr = np.concatenate(fold_ids)
        for name in (*BASELINES, "lightgbm"):
            pred = pd.concat(pred_parts[name])
            pooled = score(actual, pred)
            per_fold = [
                score(actual[folds_arr == k], pred[folds_arr == k])["mae"] for k in range(n_folds)
            ]
            rows.append(
                {
                    "method": name,
                    "horizon_min": 15 * h,
                    "day_mae": pooled["mae"],
                    "day_rmse": pooled["rmse"],
                    "n_day": pooled["n"],
                    "fold_mae": " / ".join(f"{v:.2f}" for v in per_fold),
                }
            )
    return pd.DataFrame(rows)


def improvement_over_best_baseline(table: pd.DataFrame) -> pd.DataFrame:
    """Per horizon: LightGBM MAE vs the best simple baseline, as a % reduction."""
    out = []
    for h, grp in table.groupby("horizon_min"):
        best = grp[grp["method"].isin(BASELINES)].sort_values("day_mae").iloc[0]
        model = grp[grp["method"] == "lightgbm"].iloc[0]
        out.append(
            {
                "horizon_min": h,
                "best_baseline": best["method"],
                "baseline_mae": best["day_mae"],
                "lightgbm_mae": model["day_mae"],
                "reduction_pct": 100 * (best["day_mae"] - model["day_mae"]) / best["day_mae"],
            }
        )
    return pd.DataFrame(out)
