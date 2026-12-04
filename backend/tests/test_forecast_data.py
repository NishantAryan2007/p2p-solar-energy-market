"""Tests for the solar data loader and baselines, using tiny synthetic files
written in the exact formats of the Kaggle Plant 1 CSVs."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from app.forecast.baselines import (
    persistence,
    run_baselines,
    same_time_yesterday,
    score,
)
from app.forecast.data import INTERVALS_PER_DAY, load_plant1, split_by_day

N_DAYS = 4
INVERTERS = ["inv_a", "inv_b", "inv_c", "inv_d"]


def _bell(ts: pd.Timestamp) -> float:
    """Daily solar-like curve, zero at night, peak 1000 at noon, same every day."""
    hour = ts.hour + ts.minute / 60
    if not 6 <= hour <= 18:
        return 0.0
    return 1000 * math.sin(math.pi * (hour - 6) / 12)


def _write_raw(
    raw_dir, drop_timestamps=(), drop_inverter_rows=(), scale_by_day=False
) -> None:
    grid = pd.date_range("2020-05-15", periods=N_DAYS * INTERVALS_PER_DAY, freq="15min")
    gen_rows, weather_rows = [], []
    for ts in grid:
        if ts in drop_timestamps:
            continue
        day_scale = 1 + 0.1 * (ts - grid[0]).days if scale_by_day else 1.0
        for key in INVERTERS:
            if (ts, key) in drop_inverter_rows:
                continue
            ac = _bell(ts) * day_scale
            gen_rows.append(
                f"{ts.strftime('%d-%m-%Y %H:%M')},4135001,{key},{ac * 1.04},{ac},0,100"
            )
        irr = _bell(ts) / 1000
        weather_rows.append(
            f"{ts.strftime('%Y-%m-%d %H:%M:%S')},4135001,sensor,25.0,30.0,{irr}"
        )
    (raw_dir / "Plant_1_Generation_Data.csv").write_text(
        "DATE_TIME,PLANT_ID,SOURCE_KEY,DC_POWER,AC_POWER,DAILY_YIELD,TOTAL_YIELD\n"
        + "\n".join(gen_rows)
        + "\n"
    )
    (raw_dir / "Plant_1_Weather_Sensor_Data.csv").write_text(
        "DATE_TIME,PLANT_ID,SOURCE_KEY,AMBIENT_TEMPERATURE,MODULE_TEMPERATURE,IRRADIATION\n"
        + "\n".join(weather_rows)
        + "\n"
    )


def test_both_date_formats_land_on_one_full_grid(tmp_path):
    _write_raw(tmp_path)
    df = load_plant1(tmp_path)
    assert len(df) == N_DAYS * INTERVALS_PER_DAY
    assert df.index[0] == pd.Timestamp("2020-05-15 00:00")
    assert df.index[-1] == pd.Timestamp("2020-05-18 23:45")
    assert df.index.to_series().diff().dropna().eq(pd.Timedelta("15min")).all()
    assert df["capacity_factor"].notna().all()
    assert df["irradiation"].notna().all()
    assert df.attrs["n_inverters_total"] == len(INVERTERS)


def test_capacity_factor_is_bounded_with_zero_night_and_unit_peak(tmp_path):
    _write_raw(tmp_path)
    df = load_plant1(tmp_path)
    assert df["capacity_factor"].between(0, 1).all()
    assert df.loc["2020-05-15 02:00", "capacity_factor"] == 0
    assert df["capacity_factor"].max() == pytest.approx(1.0)


def test_missing_timestamp_stays_nan_not_filled(tmp_path):
    gone = pd.Timestamp("2020-05-16 12:00")
    _write_raw(tmp_path, drop_timestamps={gone})
    df = load_plant1(tmp_path)
    assert len(df) == N_DAYS * INTERVALS_PER_DAY
    assert np.isnan(df.loc[gone, "capacity_factor"])
    assert np.isnan(df.loc[gone, "irradiation"])


def test_dropped_inverter_does_not_understate_output(tmp_path):
    noon = pd.Timestamp("2020-05-16 12:00")
    _write_raw(tmp_path, drop_inverter_rows={(noon, "inv_b")})
    df = load_plant1(tmp_path)
    assert df.loc[noon, "n_inverters"] == len(INVERTERS) - 1
    assert df.loc[noon, "capacity_factor"] == pytest.approx(1.0)


def test_interval_with_too_few_inverters_is_nan(tmp_path):
    noon = pd.Timestamp("2020-05-16 12:00")
    drops = {(noon, k) for k in INVERTERS[1:]}  # only 1 of 4 reports
    _write_raw(tmp_path, drop_inverter_rows=drops)
    df = load_plant1(tmp_path)
    assert np.isnan(df.loc[noon, "capacity_factor"])


def test_split_by_day_is_chronological_and_disjoint(tmp_path):
    _write_raw(tmp_path)
    df = load_plant1(tmp_path)
    train, test = split_by_day(df, test_days=1)
    assert train.index.max() < test.index.min()
    assert len(train) + len(test) == len(df)
    assert test.index.min() == pd.Timestamp("2020-05-18")
    with pytest.raises(ValueError):
        split_by_day(df, test_days=N_DAYS)


def test_persistence_and_yesterday_shift_by_the_right_amount(tmp_path):
    _write_raw(tmp_path)
    cf = load_plant1(tmp_path)["capacity_factor"]
    t = pd.Timestamp("2020-05-16 12:00")
    assert persistence(cf, 2)[t] == cf[t - pd.Timedelta("30min")]
    assert same_time_yesterday(cf)[t] == cf[t - pd.Timedelta("1D")]


def test_score_ignores_nan_and_respects_mask():
    idx = pd.date_range("2020-05-15", periods=4, freq="15min")
    actual = pd.Series([0.5, 0.5, np.nan, 0.5], index=idx)
    forecast = pd.Series([0.4, 0.6, 0.5, np.nan], index=idx)
    out = score(actual, forecast)
    assert out["n"] == 2
    assert out["mae"] == pytest.approx(10.0)
    masked = score(actual, forecast, pd.Series([True, False, True, True], index=idx))
    assert masked["n"] == 1
    assert score(actual, forecast, pd.Series(False, index=idx))["n"] == 0


def test_run_baselines_on_a_perfectly_periodic_series(tmp_path):
    _write_raw(tmp_path)
    df = load_plant1(tmp_path)
    table = run_baselines(df, test_days=2).set_index(["baseline", "horizon"])
    assert table.loc[("same_time_yesterday", "any"), "all_mae"] == pytest.approx(0)
    assert table.loc[("climatology", "any"), "all_mae"] == pytest.approx(0)
    assert table.loc[("persistence", "15 min"), "day_mae"] > 0
    # Farther ahead is never easier for persistence on a smooth curve.
    p = table.loc["persistence", "day_mae"]
    assert p["15 min"] <= p["30 min"] <= p["60 min"]


def test_yesterday_baseline_errors_when_days_change(tmp_path):
    _write_raw(tmp_path, scale_by_day=True)
    df = load_plant1(tmp_path)
    table = run_baselines(df, test_days=2).set_index("baseline")
    assert table.loc["same_time_yesterday", "day_mae"] > 0
