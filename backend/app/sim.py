from dataclasses import dataclass

import numpy as np

STEPS_PER_DAY = 96          # 24 h / 15 min
INTERVAL_H = 0.25           # hours per interval
HOURS = np.arange(STEPS_PER_DAY) * INTERVAL_H


@dataclass(frozen=True)
class House:
    id: str
    pv_kw: float        # panel capacity (0 = consumer only)
    base_kw: float      # always-on load
    morning_kw: float   # extra load around 07:30
    evening_kw: float   # extra load around 19:30


DEFAULT_HOUSES = (
    House("A", pv_kw=5.0, base_kw=0.3, morning_kw=0.8, evening_kw=1.5),
    House("B", pv_kw=3.0, base_kw=0.4, morning_kw=1.0, evening_kw=2.0),
    House("C", pv_kw=0.0, base_kw=0.5, morning_kw=1.2, evening_kw=2.5),
)


def cloud_factor(rng, level=0.35):
    """Shared sky: multiplier between 0.2 and 1.0 (1.0 = clear)."""
    noise = rng.normal(0.0, 1.0, STEPS_PER_DAY)
    smooth = np.convolve(noise, np.ones(6) / 6, mode="same")  # clouds last ~1.5 h
    return np.clip(1.0 - level * np.abs(smooth) * 2.0, 0.2, 1.0)


def solar_kw(house, clouds, rng, sunrise=6.0, sunset=18.5):
    """Solar power in kW: bell curve x clouds x small noise."""
    if house.pv_kw == 0:
        return np.zeros(STEPS_PER_DAY)
    day_fraction = np.clip((HOURS - sunrise) / (sunset - sunrise), 0.0, 1.0)
    clear_sky = np.sin(np.pi * day_fraction) ** 1.3
    clear_sky = np.where((HOURS > sunrise) & (HOURS < sunset), clear_sky, 0.0)  # exactly 0 at night
    jitter = rng.normal(1.0, 0.03, STEPS_PER_DAY)
    return house.pv_kw * clear_sky * clouds * jitter


def load_kw(house, rng):
    """Consumption in kW: base + morning peak + evening peak + noise."""
    def peak(centre, width):
        return np.exp(-0.5 * ((HOURS - centre) / width) ** 2)

    load = (house.base_kw
            + house.morning_kw * peak(7.5, 1.0)
            + house.evening_kw * peak(19.5, 1.8))
    return load * np.clip(rng.normal(1.0, 0.08, STEPS_PER_DAY), 0.7, 1.3)


def simulate_day(seed=42, houses=DEFAULT_HOUSES):
    """Returns {house_id: {"gen_kwh", "load_kwh", "net_kwh"}}.
    net > 0 means surplus to sell, net < 0 means shortfall to buy."""
    rng = np.random.default_rng(seed)
    clouds = cloud_factor(rng)
    result = {}
    for h in houses:
        gen = solar_kw(h, clouds, rng) * INTERVAL_H
        load = load_kw(h, rng) * INTERVAL_H
        result[h.id] = {"gen_kwh": gen, "load_kwh": load, "net_kwh": gen - load}
    return result