import pytest

from simulator.battery import Battery


def make(**kw):
    args = dict(capacity_wh=1000, soc=0.5, min_soc=0.2, max_soc=0.9, max_charge_w=400, max_discharge_w=300,
                charge_efficiency=0.9, discharge_efficiency=0.8)
    args.update(kw)
    return Battery(**args)


def test_never_above_max_soc():
    b = make()
    for _ in range(100):
        b.charge(10_000, 1.0)
    assert b.soc == pytest.approx(0.9)


def test_never_below_min_soc():
    b = make()
    for _ in range(100):
        b.discharge(10_000, 1.0)
    assert b.soc == pytest.approx(0.2)


def test_charge_respects_power_limit_and_losses():
    b = make(soc=0.2)
    taken = b.charge(1000, 0.5)
    assert taken == pytest.approx(400)  # power limit
    assert b.energy_wh == pytest.approx(200 + 400 * 0.5 * 0.9)  # 10% charging loss


def test_discharge_respects_power_limit_and_losses():
    b = make(soc=0.9)
    given = b.discharge(1000, 0.5)
    assert given == pytest.approx(300)
    assert b.energy_wh == pytest.approx(900 - 300 * 0.5 / 0.8)  # 20% discharging loss


def test_full_battery_takes_nothing_and_empty_gives_nothing():
    assert make(soc=0.9).charge(100, 0.25) == 0
    assert make(soc=0.2).discharge(100, 0.25) == 0


def test_last_bit_of_room_is_exact():
    b = make(soc=0.89)  # 10 Wh of room
    taken = b.charge(400, 1.0)
    assert taken == pytest.approx(10 / 0.9)
    assert b.soc == pytest.approx(0.9)


@pytest.mark.parametrize("kw", [dict(soc=0.95), dict(min_soc=0.9, max_soc=0.5), dict(capacity_wh=0),
                                dict(charge_efficiency=1.5)])
def test_invalid_settings_are_rejected(kw):
    with pytest.raises(ValueError):
        make(**kw)
