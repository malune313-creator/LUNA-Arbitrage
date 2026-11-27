from decimal import Decimal

from luna.min_notional_floor import quote_of, strict_min_notional


def test_live_value_is_used_not_the_documented_floor():
    # Owner decision 2026-11-27: live minOrders (500000 rial, 0.5 USDT) is the minimum.
    assert strict_min_notional("IRT", Decimal("500000")) == Decimal("500000")
    assert strict_min_notional("USDT", Decimal("0.5")) == Decimal("0.5")


def test_documented_floors_are_kept_for_reference_only():
    from luna.min_notional_floor import DOCUMENTED_FLOOR_BY_QUOTE
    assert DOCUMENTED_FLOOR_BY_QUOTE == {"IRT": Decimal("3000000"), "USDT": Decimal("11")}


def test_missing_value_stays_missing_and_unknown_quote_is_unchanged():
    assert strict_min_notional("IRT", None) is None
    assert strict_min_notional("EUR", Decimal("7")) == Decimal("7")
    assert strict_min_notional(None, Decimal("7")) == Decimal("7")


def test_quote_of_symbols():
    assert quote_of("BTCIRT") == "IRT"
    assert quote_of("ETHUSDT") == "USDT"
    assert quote_of("BTCEUR") is None
