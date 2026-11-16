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
