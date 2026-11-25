import numpy as np
import pandas as pd
import pytest

from simulator.grid import RationingPattern, generate_availability, load_grid_log

INDEX = pd.date_range("2024-01-01", periods=30 * 96, freq="15min")


def test_share_of_grid_time_matches_pattern():
    avail = generate_availability(INDEX, 0.25, RationingPattern(2, 4, 0.5), np.random.default_rng(3))
    assert avail.mean() == pytest.approx(2 / 6, abs=0.04)


def test_same_seed_same_power_cuts():
    p = RationingPattern(2, 4, 0.5, 0.1)
    a = generate_availability(INDEX, 0.25, p, np.random.default_rng(5))
    b = generate_availability(INDEX, 0.25, p, np.random.default_rng(5))
    c = generate_availability(INDEX, 0.25, p, np.random.default_rng(6))
    assert (a == b).all()
    assert (a != c).any()


def test_always_on_and_always_off():
    assert generate_availability(INDEX, 0.25, RationingPattern(1, 0), np.random.default_rng(0)).all()
    assert not generate_availability(INDEX, 0.25, RationingPattern(0, 1), np.random.default_rng(0)).any()


def test_skipped_periods_reduce_grid_time():
    full = generate_availability(INDEX, 0.25, RationingPattern(2, 4, 0, 0.0), np.random.default_rng(1))
    skip = generate_availability(INDEX, 0.25, RationingPattern(2, 4, 0, 0.5), np.random.default_rng(1))
    assert skip.mean() < full.mean()


def test_grid_log_file(tmp_path):
    f = tmp_path / "log.csv"
    f.write_text("start,end\n2024-01-01 08:00,2024-01-01 10:00\n2024-01-02 20:00,2024-01-02 21:30\n")
    two_days = INDEX[: 2 * 96]
    avail = load_grid_log(f, two_days)
    assert avail.sum() == 8 + 6  # 2 h + 1.5 h in 15-minute steps
    assert avail[two_days.get_loc(pd.Timestamp("2024-01-01 09:45"))]
    assert not avail[two_days.get_loc(pd.Timestamp("2024-01-01 10:00"))]


def test_grid_log_must_cover_the_period(tmp_path):
    # days outside the log are unknown: they must not silently become "grid off"
    f = tmp_path / "log.csv"
    f.write_text("start,end\n2026-11-20 08:00,2026-11-20 10:00\n")
    with pytest.raises(ValueError, match="covers"):
        load_grid_log(f, INDEX)


@pytest.mark.parametrize("seed", range(40))
def test_every_seed_gives_real_power_cuts(seed):
    # a first "on" period that ends before the start of the run must not switch the grid on for the whole run
    p = RationingPattern(2, 4, 0.5, 0.1)
    hours_per_day = generate_availability(INDEX, 0.25, p, np.random.default_rng(seed)).mean() * 24
    assert 5 <= hours_per_day <= 10  # expected 24 x 2/6 x 0.9 = 7.2 h


def test_grid_log_must_cover_the_end_of_the_period(tmp_path):
    f = tmp_path / "log.csv"
    f.write_text("start,end\n2024-01-01 08:00,2024-01-01 10:00\n2024-01-02 23:00,2024-01-03 01:00\n")
    load_grid_log(f, INDEX[: 2 * 96])  # two recorded days: fine
    with pytest.raises(ValueError, match="covers"):
        load_grid_log(f, INDEX[: 3 * 96])  # the period past midnight does not make day 3 recorded
