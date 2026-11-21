from decimal import Decimal as D

import pytest

from luna.leg_depth import leg_depth_ratios, thin_legs
from luna.cycle_pricing import LegQuote, MarketSpec
from luna.orderbook import Level, OrderBook

from types import SimpleNamespace

def quote(gross_base_leg=D("10")):
    legs = (LegQuote("BTCIRT", "IRT", "BTC", D("1000"), gross_base_leg, D("0"), gross_base_leg, 1),)
    return SimpleNamespace(legs=legs)

def test_buy_leg_ratio_uses_ask_depth():
    markets = {"BTCIRT": MarketSpec("BTCIRT", "BTC", "IRT", D("0"))}
    books = {"BTCIRT": OrderBook("BTCIRT", (Level(D("99"), D("100")),), (Level(D("100"), D("15")),), 1, 1)}
    ratios = leg_depth_ratios(quote(D("10")), markets, books)
    assert ratios["BTCIRT"] == D("1.5")

def test_thin_legs_flags_below_threshold():
    assert thin_legs({"A": D("1.5"), "B": D("3")}, D("2")) == ("A",)
    assert thin_legs({"A": D("2")}, D("2")) == ()

def test_invalid_threshold_rejected():
    with pytest.raises(ValueError):
        thin_legs({"A": D("1")}, D("0"))

def test_leg_asset_must_match_market():
    markets = {"BTCIRT": MarketSpec("BTCIRT", "BTC", "IRT", D("0"))}
    books = {"BTCIRT": OrderBook("BTCIRT", (Level(D("99"), D("1")),), (Level(D("100"), D("1")),), 1, 1)}
    bad = SimpleNamespace(legs=(LegQuote("BTCIRT", "USDT", "DOGE", D("1"), D("1"), D("0"), D("1"), 1),))
    with pytest.raises(ValueError):
        leg_depth_ratios(bad, markets, books)
