from decimal import Decimal

from luna.min_notional_floor import quote_of, strict_min_notional


def test_live_value_below_documented_floor_is_raised():
    # live /v2/options: 500000 rial; docs SmallOrder: 3,000,000 rial. The stricter value is used.
    assert strict_min_notional("IRT", Decimal("500000")) == Decimal("3000000")
    assert strict_min_notional("USDT", Decimal("0.5")) == Decimal("11")


def test_live_value_above_floor_is_kept():
    assert strict_min_notional("IRT", Decimal("5000000")) == Decimal("5000000")


def test_missing_value_stays_missing_and_unknown_quote_is_unchanged():
    assert strict_min_notional("IRT", None) is None
    assert strict_min_notional("EUR", Decimal("7")) == Decimal("7")
    assert strict_min_notional(None, Decimal("7")) == Decimal("7")


def test_quote_of_symbols():
    assert quote_of("BTCIRT") == "IRT"
    assert quote_of("ETHUSDT") == "USDT"
    assert quote_of("BTCEUR") is None
