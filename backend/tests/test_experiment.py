import numpy as np
import pytest

from app import sim
from app.forecast.experiment import (
    DEMO_HOUSES,
    LARGE_HOUSES,
    STRATEGIES,
    headline,
    run_experiment,
)
from tests.synthetic import make_plant_df


@pytest.fixture(scope="module")
def table():
    df = make_plant_df(days=20, gap_rows=4)
    return run_experiment(df, LARGE_HOUSES, horizons=(1, 4), n_folds=2, test_days=3)


def test_one_row_per_horizon_and_strategy(table):
    assert len(table) == 2 * len(STRATEGIES)
    assert set(table["strategy"]) == set(STRATEGIES)
    assert set(table["horizon_min"]) == {15, 60}


def test_perfect_foresight_has_no_regret_and_full_capture(table):
    perfect = table[table["strategy"] == "perfect_foresight"]
    assert (perfect["regret"] == 0).all()
    assert perfect["capture_pct"].eq(100).all()


def test_p2p_market_saves_money_compared_with_grid_only(table):
    perfect = table[table["strategy"] == "perfect_foresight"]
    assert (perfect["saving_pct"] > 0).all()
    grid = table[table["strategy"] == "grid_only"]
    assert (grid["saving_pct"] == 0).all()


def test_forecast_strategies_report_errors_and_per_window_regret(table):
    row = table[(table["strategy"] == "lightgbm") & (table["horizon_min"] == 15)].iloc[0]
    assert row["forecast_mae_kwh"] > 0
    assert len(row["fold_regret"].split(" / ")) == 2


def test_headline_has_one_row_per_horizon(table):
    h = headline(table)
    assert list(h["horizon_min"]) == [15, 60]
    assert set(h["best_simple"]) <= {"persistence", "climatology", "scaled_persistence"}


def test_the_experiment_is_deterministic():
    df = make_plant_df(days=20, gap_rows=0)
    a = run_experiment(df, DEMO_HOUSES, horizons=(2,), n_folds=2, test_days=3)
    b = run_experiment(df, DEMO_HOUSES, horizons=(2,), n_folds=2, test_days=3)
    assert a.equals(b)


def test_load_is_the_expected_profile_times_the_seeded_noise():
    house = sim.DEFAULT_HOUSES[0]
    noisy = sim.load_kw(house, np.random.default_rng(1))
    noise = np.clip(np.random.default_rng(1).normal(1.0, 0.08, sim.STEPS_PER_DAY), 0.7, 1.3)
    np.testing.assert_allclose(noisy, sim.load_profile_kw(house) * noise)
