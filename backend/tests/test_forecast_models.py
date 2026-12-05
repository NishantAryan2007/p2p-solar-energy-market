"""Tests for the features, the LightGBM forecaster and the rolling evaluation (synthetic data)."""

import numpy as np
import pandas as pd
import pytest

from app.forecast.evaluate import evaluate, fold_splits, improvement_over_best_baseline
from app.forecast.features import FEATURE_COLUMNS, build_features, daily_profile
from app.forecast.models import Forecaster, train
from tests.synthetic import make_plant_df


@pytest.fixture(scope="module")
def df():
    return make_plant_df(days=14)


def test_features_never_look_past_the_issue_time(df):
    """Changing every value from row k onward must not change features for rows < k + horizon."""
    h, k = 4, 600
    profile = daily_profile(df["capacity_factor"].iloc[:k])
    changed = df.copy()
    changed.iloc[k:, :] = 123.0
    a = build_features(df, h, profile).iloc[: k + h]
    b = build_features(changed, h, profile).iloc[: k + h]
    pd.testing.assert_frame_equal(a, b)


def test_time_features_depend_only_on_the_timestamp(df):
    profile = daily_profile(df["capacity_factor"])
    a = build_features(df, 2, profile)
    b = build_features(df.assign(capacity_factor=0.5), 2, profile)
    pd.testing.assert_series_equal(a["tod"], b["tod"])
    pd.testing.assert_series_equal(a["clim_target"], b["clim_target"])


def test_forecast_is_zero_at_night_and_within_capacity(df):
    pred = train(df.iloc[: 10 * 96], horizon=2).predict(df)
    night = (df.index.hour < 5) | (df.index.hour > 19)
    assert (pred[night] == 0).all()
    assert pred.between(0, 1).all()


@pytest.mark.parametrize("horizon", [1, 4])
def test_model_beats_climatology_when_clouds_persist(df, horizon):
    table = evaluate(df, horizons=(horizon,), n_folds=2, test_days=3)
    mae = table.set_index("method")["day_mae"]
    assert mae["lightgbm"] < mae["climatology"]


def test_save_and_load_give_the_same_forecast(df, tmp_path):
    model = train(df.iloc[: 10 * 96], horizon=2)
    model.save(tmp_path)
    again = Forecaster.load(tmp_path, horizon=2)
    np.testing.assert_allclose(again.predict(df), model.predict(df), atol=1e-9)


def test_training_is_reproducible(df):
    a = train(df.iloc[: 10 * 96], horizon=1).predict(df)
    b = train(df.iloc[: 10 * 96], horizon=1).predict(df)
    pd.testing.assert_series_equal(a, b)


def test_folds_are_chronological_and_disjoint(df):
    folds = fold_splits(df, n_folds=2, test_days=3)
    assert len(folds) == 2
    for train_df, test_df in folds:
        assert train_df.index.max() < test_df.index.min()
    assert folds[0][1].index.max() < folds[1][1].index.min()


def test_too_few_days_is_rejected(df):
    with pytest.raises(ValueError):
        fold_splits(df, n_folds=3, test_days=5)


def test_evaluate_scores_every_method_on_the_same_rows(df):
    table = evaluate(df, horizons=(1, 2), n_folds=2, test_days=3)
    assert set(table["method"]) == {"persistence", "climatology", "scaled_persistence", "lightgbm"}
    assert set(table["horizon_min"]) == {15, 30}
    for _, grp in table.groupby("horizon_min"):
        assert grp["n_day"].nunique() == 1
    gain = improvement_over_best_baseline(table)
    assert list(gain["horizon_min"]) == [15, 30]
    assert len(FEATURE_COLUMNS) == len(set(FEATURE_COLUMNS))
