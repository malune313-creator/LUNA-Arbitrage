from decimal import Decimal

from luna.min_notional_floor import quote_of, min_notional_for


def test_live_value_is_the_only_minimum_order_value():
    # DECISION-6 (owner, 2026-11-28): live minOrders (500000 rial, 0.5 USDT) is the minimum; no documented floor.
    assert min_notional_for("IRT", Decimal("500000")) == Decimal("500000")
    assert min_notional_for("USDT", Decimal("0.5")) == Decimal("0.5")



def test_missing_value_stays_missing_and_unknown_quote_is_unchanged():
    assert min_notional_for("IRT", None) is None
    assert min_notional_for("EUR", Decimal("7")) == Decimal("7")
    assert min_notional_for(None, Decimal("7")) == Decimal("7")


def test_quote_of_symbols():
    assert quote_of("BTCIRT") == "IRT"
    assert quote_of("ETHUSDT") == "USDT"
    assert quote_of("BTCEUR") is None


def test_owner_minimum_buy_is_fifty_thousand_toman_and_half_a_tether():
    # Owner, 2026-11-27: minimum buy value 50,000 toman (1 toman = 10 rial) and 0.5 USDT.
    toman_in_rial = Decimal("10")
    assert min_notional_for("IRT", Decimal("50000") * toman_in_rial) == Decimal("500000")
    assert min_notional_for("USDT", Decimal("0.5")) == Decimal("0.5")
