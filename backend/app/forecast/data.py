"""Load the Kaggle "Solar Power Generation Data" (Plant 1) as one clean series.

The raw files have one row per inverter per timestamp and use different date
formats. This module turns them into a single 15-minute DataFrame on a
complete grid (96 rows per day). Missing intervals stay NaN; nothing is
interpolated, so baselines and models never train or score on invented data.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

INTERVALS_PER_DAY = 96
FREQ = "15min"
DAYLIGHT_IRRADIATION = 0.01  # kW/m2; below this the interval counts as night
MIN_INVERTER_FRACTION = 0.5  # fewer inverters reporting than this -> interval is NaN

DEFAULT_RAW_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"
GENERATION_FILE = "Plant_1_Generation_Data.csv"
WEATHER_FILE = "Plant_1_Weather_Sensor_Data.csv"


def _load_generation(path: Path) -> pd.DataFrame:
    raw = pd.read_csv(path)
    # Generation file is day-first: 15-05-2020 00:00
    raw["DATE_TIME"] = pd.to_datetime(raw["DATE_TIME"], format="%d-%m-%Y %H:%M")
    n_total = raw["SOURCE_KEY"].nunique()
    grouped = raw.groupby("DATE_TIME").agg(
        ac_mean_kw=("AC_POWER", "mean"),
        n_inverters=("SOURCE_KEY", "nunique"),
    )
    # Mean per reporting inverter, so an interval where an inverter dropped out
    # is not understated the way a plain sum would be.
    too_few = grouped["n_inverters"] < MIN_INVERTER_FRACTION * n_total
    grouped.loc[too_few, "ac_mean_kw"] = float("nan")
    grouped.attrs["n_inverters_total"] = n_total
    return grouped


def _load_weather(path: Path) -> pd.DataFrame:
    raw = pd.read_csv(path)
    # Weather file is year-first: 2020-05-15 00:00:00
    raw["DATE_TIME"] = pd.to_datetime(raw["DATE_TIME"], format="%Y-%m-%d %H:%M:%S")
    weather = raw.groupby("DATE_TIME")[
        ["AMBIENT_TEMPERATURE", "MODULE_TEMPERATURE", "IRRADIATION"]
    ].mean()
    return weather.rename(
        columns={
            "AMBIENT_TEMPERATURE": "ambient_temp_c",
            "MODULE_TEMPERATURE": "module_temp_c",
            "IRRADIATION": "irradiation",
        }
    )


def load_plant1(raw_dir: Path | str | None = None) -> pd.DataFrame:
    """Return Plant 1 on a full 15-minute grid.

    Columns:
      capacity_factor  plant output as a fraction of its observed peak (0..1)
      n_inverters      inverters that reported in the interval
      irradiation, ambient_temp_c, module_temp_c   weather sensor readings

    capacity_factor = mean AC power per reporting inverter / the largest such
    mean in the data. It is a scaling constant (stored in
    df.attrs["rated_kw_per_inverter"]), used so a house can later multiply it
    by its own pv_kw.
    """
    raw_dir = Path(raw_dir) if raw_dir is not None else DEFAULT_RAW_DIR
    gen = _load_generation(raw_dir / GENERATION_FILE)
    weather = _load_weather(raw_dir / WEATHER_FILE)

    start = min(gen.index.min(), weather.index.min()).normalize()
    end = max(gen.index.max(), weather.index.max()).normalize()
    grid = pd.date_range(
        start, end + pd.Timedelta(days=1) - pd.Timedelta(FREQ), freq=FREQ
    )

    rated = float(gen["ac_mean_kw"].max())
    out = pd.DataFrame(index=grid)
    out.index.name = "timestamp"
    out["capacity_factor"] = (gen["ac_mean_kw"] / rated).reindex(grid).clip(0.0, 1.0)
    out["n_inverters"] = gen["n_inverters"].reindex(grid)
    out = out.join(weather.reindex(grid))
    out.attrs["rated_kw_per_inverter"] = rated
    out.attrs["n_inverters_total"] = gen.attrs["n_inverters_total"]
    return out


def split_by_day(
    df: pd.DataFrame, test_days: int = 7
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Chronological split: earlier days train, the last `test_days` days test."""
    days = df.index.normalize().unique().sort_values()
    if not 0 < test_days < len(days):
        raise ValueError(f"test_days must be between 1 and {len(days) - 1}")
    cutoff = days[-test_days]
    return df[df.index < cutoff], df[df.index >= cutoff]
