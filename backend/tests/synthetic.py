"""A synthetic Plant 1 table with persistent clouds, in the shape load_plant1() returns."""

import numpy as np
import pandas as pd

from app.forecast.data import INTERVALS_PER_DAY


def make_plant_df(days: int = 14, seed: int = 0, gap_rows: int = 6) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    n = days * INTERVALS_PER_DAY
    idx = pd.date_range("2020-05-15", periods=n, freq="15min", name="timestamp")
    hour = idx.hour + idx.minute / 60
    clear = np.where((hour >= 6) & (hour <= 18), np.sin(np.pi * (hour - 6) / 12) ** 1.2, 0.0)

    cloud = np.zeros(n)  # AR(1): a cloudy interval is usually followed by another cloudy one
    for i in range(1, n):
        cloud[i] = 0.95 * cloud[i - 1] + rng.normal(0, 0.15)
    sky = np.clip(1 - 0.5 * np.abs(cloud), 0.15, 1.0)

    cf = clear * sky
    df = pd.DataFrame(
        {
            "capacity_factor": cf,
            "n_inverters": 4.0,
            "irradiation": cf * 1.0,
            "ambient_temp_c": 25 + 5 * clear,
            "module_temp_c": 25 + 20 * cf,
        },
        index=idx,
    )
    if gap_rows:
        df.loc[df.index[rng.choice(n, gap_rows, replace=False)], "capacity_factor"] = np.nan
    return df
