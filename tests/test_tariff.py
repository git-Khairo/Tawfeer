import pytest

from core.tariff import Tariff, Tier

TARIFF = Tariff(tiers=(Tier(300, 600), Tier(None, 1400)), cycle_days=60)


def test_first_tier_only():
    assert TARIFF.cost(200) == pytest.approx(200 * 600)


def test_two_tiers():
    assert TARIFF.cost(500) == pytest.approx(300 * 600 + 200 * 1400)


def test_tiers_scale_with_period():
    # 30 days -> the first tier is 150 kWh
    assert TARIFF.cost(200, days=30) == pytest.approx(150 * 600 + 50 * 1400)


def test_zero_energy_costs_nothing():
    assert TARIFF.cost(0) == 0


@pytest.mark.parametrize("tiers", [(), (Tier(300, 600),), (Tier(300, 1), Tier(100, 2), Tier(None, 3))])
def test_bad_tiers_rejected(tiers):
    with pytest.raises(ValueError):
        Tariff(tiers=tiers)


def test_negative_energy_rejected():
    with pytest.raises(ValueError):
        TARIFF.cost(-1)


def test_each_cycle_is_billed_on_its_own():
    # 250 kWh in one cycle and 450 in the next: the price levels restart every cycle
    import numpy as np
    import pandas as pd

    from simulator.metrics import _bills

    class Sc:
        tariff = TARIFF
        step_hours = 1.0

    steps = 60 * 24
    grid_w = np.r_[np.full(steps, 250_000 / steps), np.full(steps, 450_000 / steps)]
    log = pd.DataFrame({"grid_w": grid_w})
    total, per_cycle = _bills(log, Sc)
    assert total == pytest.approx(250 * 600 + (300 * 600 + 150 * 1400))  # 540,000, not the pooled 500,000
    assert per_cycle == pytest.approx(total / 2)


def test_a_short_last_cycle_gets_smaller_price_levels():
    import numpy as np
    import pandas as pd

    from simulator.metrics import _bills

    class Sc:
        tariff = TARIFF
        step_hours = 1.0

    full, short = 60 * 24, 30 * 24
    grid_w = np.r_[np.full(full, 400_000 / full), np.full(short, 200_000 / short)]
    total, per_cycle = _bills(pd.DataFrame({"grid_w": grid_w}), Sc)
    assert per_cycle == pytest.approx(300 * 600 + 100 * 1400)  # only the full cycle
    assert total == pytest.approx(per_cycle + 150 * 600 + 50 * 1400)  # 30 days: first level is 150 kWh
