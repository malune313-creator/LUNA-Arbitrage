"""Structural tests for the synthetic fee-tier simulation (tools/fee_tier_simulation).

These check the arithmetic and the feedback rule only. The tier schedule is synthetic, so no test
here establishes a Nobitex fee tier or a profit.
"""
import importlib.util
import sys
from decimal import Decimal as D
from pathlib import Path

import pytest

_PATH = Path(__file__).resolve().parents[1] / "tools" / "fee_tier_simulation" / "simulate.py"
_spec = importlib.util.spec_from_file_location("fee_tier_simulation", _PATH)
sim = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = sim
_spec.loader.exec_module(sim)


def test_fee_follows_the_highest_threshold_reached():
    assert sim.fee_for_volume(D("0")) == D("0.0025")
    assert sim.fee_for_volume(D("9999999999")) == D("0.0025")
    assert sim.fee_for_volume(D("10000000000")) == D("0.0020")
    assert sim.fee_for_volume(D("40000000000")) == D("0.0015")
    assert sim.fee_for_volume(D("100000000000")) == D("0.0010")


def test_fee_never_increases_with_volume():
    volumes = [D(v) for v in (0, 5 * 10**9, 10**10, 4 * 10**10, 10**11, 10**12)]
    fees = [sim.fee_for_volume(v) for v in volumes]
    assert fees == sorted(fees, reverse=True)


def test_negative_volume_and_missing_zero_threshold_fail_closed():
    with pytest.raises(ValueError):
        sim.fee_for_volume(D("-1"))
    with pytest.raises(ValueError):
        sim.fee_for_volume(D("5"), schedule=((D("10"), D("0.001")),))


def test_fee_bill_check_matches_the_100m_example():
    vol = sim.implied_volume_for_bill(D("100000000"), D("0.0025"))
    assert vol == D("40000000000")
    assert D("0.0025") * vol == D("100000000")


def test_month_one_uses_start_volume_and_later_months_use_previous_volume():
    rows = sim.simulate(capital=D("1000000"), legs=3, cycles_per_month=100,
                        gross_return=D("0.01"), months=3)
    assert rows[0].fee_rate == D("0.0025")
    assert rows[1].prev_volume == rows[0].volume
    assert rows[1].fee_rate == sim.fee_for_volume(rows[0].volume)


def test_higher_volume_raises_monthly_net_under_the_same_gross_return():
    small = sim.simulate(capital=D("1000000"), legs=3, cycles_per_month=10,
                         gross_return=D("0.01"), months=2)
    big = sim.simulate(capital=D("1000000"), legs=3, cycles_per_month=100_000,
                       gross_return=D("0.01"), months=2)
    assert big[1].fee_rate <= small[1].fee_rate
    assert big[1].net_per_cycle > small[1].net_per_cycle


def test_net_is_zero_at_break_even_gross():
    for rate in (D("0.0025"), D("0.0010")):
        gross = sim.break_even_gross(rate, 3)
        assert (1 + gross) * (1 - rate) ** 3 == pytest.approx(1)
    assert sim.break_even_gross(D("0"), 3) == 0


def test_invalid_parameters_are_rejected():
    with pytest.raises(ValueError):
        sim.simulate(capital=D("0"), legs=3, cycles_per_month=1, gross_return=D("0.01"))
    with pytest.raises(ValueError):
        sim.simulate(capital=D("1"), legs=1, cycles_per_month=1, gross_return=D("0.01"))
    with pytest.raises(ValueError):
        sim.simulate(capital=D("1"), legs=3, cycles_per_month=1, gross_return=D("-1"))
