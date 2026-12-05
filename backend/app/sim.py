"""Solar generation and household load simulation.

Produces one day of energy data per house in 15-minute intervals.
All outputs are in kWh per interval (not kW), because the market trades energy.

Design notes:
- Weather (cloud cover) is SHARED across houses: neighbours see the same sky.
- Everything is driven by one seed, so a run is exactly reproducible.
"""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

Series = NDArray[np.float64]

STEPS_PER_DAY = 96  # 24 h / 15 min
INTERVAL_H = 0.25  # hours per interval
HOURS: Series = np.arange(STEPS_PER_DAY) * INTERVAL_H  # 0.0, 0.25, ... 23.75


@dataclass(frozen=True)
class House:
    id: str
    pv_kw: float  # panel capacity (0 = consumer only)
    base_kw: float  # always-on load
    morning_kw: float  # extra load around 07:30
    evening_kw: float  # extra load around 19:30


DEFAULT_HOUSES = (
    House("A", pv_kw=5.0, base_kw=0.3, morning_kw=0.8, evening_kw=1.5),
    House("B", pv_kw=3.0, base_kw=0.4, morning_kw=1.0, evening_kw=2.0),
    House("C", pv_kw=0.0, base_kw=0.5, morning_kw=1.2, evening_kw=2.5),
)


def cloud_factor(rng: np.random.Generator, level: float = 0.35) -> Series:
    """Shared sky: multiplier between 0.2 and 1.0 (1.0 = clear)."""
    noise = rng.normal(0.0, 1.0, STEPS_PER_DAY)
    smooth = np.convolve(noise, np.ones(6) / 6, mode="same")  # clouds last ~1.5 h
    return np.clip(1.0 - level * np.abs(smooth) * 2.0, 0.2, 1.0)


def solar_kw(
    house: House,
    clouds: Series,
    rng: np.random.Generator,
    sunrise: float = 6.0,
    sunset: float = 18.5,
) -> Series:
    """Solar power in kW: bell curve x clouds x small noise."""
    if house.pv_kw == 0:
        return np.zeros(STEPS_PER_DAY)
    day_fraction = np.clip((HOURS - sunrise) / (sunset - sunrise), 0.0, 1.0)
    clear_sky = np.sin(np.pi * day_fraction) ** 1.3
    # exactly 0 at night (sin(pi) is not exactly 0 in floating point)
    clear_sky = np.where((sunrise < HOURS) & (sunset > HOURS), clear_sky, 0.0)
    jitter = rng.normal(1.0, 0.03, STEPS_PER_DAY)
    return house.pv_kw * clear_sky * clouds * jitter


def load_profile_kw(house: House) -> Series:
    """Expected consumption in kW: base + morning peak + evening peak, without noise."""

    def peak(centre: float, width: float) -> Series:
        return np.exp(-0.5 * ((HOURS - centre) / width) ** 2)

    return house.base_kw + house.morning_kw * peak(7.5, 1.0) + house.evening_kw * peak(19.5, 1.8)


def load_kw(house: House, rng: np.random.Generator) -> Series:
    """Consumption in kW: the expected profile times random noise."""
    return load_profile_kw(house) * np.clip(rng.normal(1.0, 0.08, STEPS_PER_DAY), 0.7, 1.3)


def simulate_day(
    seed: int = 42, houses: tuple[House, ...] = DEFAULT_HOUSES
) -> dict[str, dict[str, Series]]:
    """Returns {house_id: {"gen_kwh", "load_kwh", "net_kwh"}}.

    net > 0 means surplus to sell, net < 0 means shortfall to buy.
    """
    rng = np.random.default_rng(seed)
    clouds = cloud_factor(rng)
    result: dict[str, dict[str, Series]] = {}
    for h in houses:
        gen = solar_kw(h, clouds, rng) * INTERVAL_H
        load = load_kw(h, rng) * INTERVAL_H
        result[h.id] = {"gen_kwh": gen, "load_kwh": load, "net_kwh": gen - load}
    return result
