import numpy as np

from app import sim


def test_shapes():
    for d in sim.simulate_day().values():
        assert len(d["gen_kwh"]) == sim.STEPS_PER_DAY


def test_same_seed_same_result():
    a, b = sim.simulate_day(seed=1), sim.simulate_day(seed=1)
    assert np.array_equal(a["A"]["gen_kwh"], b["A"]["gen_kwh"])


def test_different_seed_differs():
    a, b = sim.simulate_day(seed=1), sim.simulate_day(seed=2)
    assert not np.array_equal(a["A"]["gen_kwh"], b["A"]["gen_kwh"])


def test_no_solar_at_night():
    gen = sim.simulate_day()["A"]["gen_kwh"]
    night = (sim.HOURS < 5.5) | (sim.HOURS > 19.0)
    assert np.all(gen[night] == 0)


def test_consumer_has_no_generation():
    assert np.all(sim.simulate_day()["C"]["gen_kwh"] == 0)


def test_values_not_negative():
    for d in sim.simulate_day().values():
        assert np.all(d["gen_kwh"] >= 0)
        assert np.all(d["load_kwh"] > 0)


def test_net_is_gen_minus_load():
    d = sim.simulate_day()["B"]
    assert np.allclose(d["net_kwh"], d["gen_kwh"] - d["load_kwh"])