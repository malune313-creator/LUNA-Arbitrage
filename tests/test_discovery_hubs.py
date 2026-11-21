"""Regression: discover() must honor config.hubs when building the graph (found on real IRT data)."""
from decimal import Decimal as D

from luna.cycle_pricing import MarketSpec
from luna.discovery import DiscoveryConfig, discover
from luna.market_constraints import MarketConstraints
from luna.orderbook import Level, OrderBook


def _books():
    def ob(sym, bid, ask):
        return OrderBook(sym, (Level(D(bid), D("100")),), (Level(D(ask), D("100")),), 1000, 1000)
    return {
        "USDTIRT": ob("USDTIRT", "100.5", "100.6"),
        "MAGICIRT": ob("MAGICIRT", "0.9", "1.0"),
        "MAGICUSDT": ob("MAGICUSDT", "0.0099", "0.0100"),
    }


def _markets():
    return {
        "USDTIRT": MarketSpec("USDTIRT", "USDT", "IRT", D("0")),
        "MAGICIRT": MarketSpec("MAGICIRT", "MAGIC", "IRT", D("0")),
        "MAGICUSDT": MarketSpec("MAGICUSDT", "MAGIC", "USDT", D("0")),
    }


def _constraints():
    rule = MarketConstraints(D("0.00000001"), D("0.00000001"), D("0"), D("0"))
    return {m: rule for m in _markets()}


def test_custom_irt_hub_produces_cycles_when_configured():
    cfg = DiscoveryConfig(hubs=frozenset({"IRT", "USDT"}), origins=frozenset({"IRT", "USDT"}))
    result = discover(_markets(), _books(), _constraints(), cfg)
    assert result.cycles_considered > 0


def test_default_irr_hub_rejects_irt_markets_as_before():
    result = discover(_markets(), _books(), _constraints(), DiscoveryConfig())
    assert result.cycles_considered == 0


def test_default_max_legs_is_four_under_two_hub_policy():
    import pytest
    from luna.discovery import DiscoveryConfig
    assert DiscoveryConfig().max_legs == 4
    with pytest.raises(ValueError, match="<= 4"):
        DiscoveryConfig(max_legs=5)
