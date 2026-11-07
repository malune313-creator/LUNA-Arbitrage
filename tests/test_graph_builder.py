import pytest

from luna.cycle_pricing import MarketSpec
from luna.graph_builder import build_conversion_edges
from decimal import Decimal


def market(symbol, base, quote):
    return MarketSpec(symbol, base, quote, Decimal("0.001"))


def test_each_market_creates_both_directed_conversion_edges():
    edges = build_conversion_edges([market("BTCIRT", "BTC", "IRR")])
    assert {(e.source_asset, e.target_asset) for e in edges} == {
        ("IRR", "BTC"), ("BTC", "IRR")
    }


def test_multiple_markets_create_deterministically_sorted_edges():
    markets = [market("ETHIRT", "ETH", "IRR"), market("BTCIRT", "BTC", "IRR")]
    assert build_conversion_edges(markets) == build_conversion_edges(reversed(markets))


def test_duplicate_market_symbols_rejected():
    with pytest.raises(ValueError, match="duplicate market"):
        build_conversion_edges([
            market("BTCIRT", "BTC", "IRR"),
            market("BTCIRT", "BTC", "IRR"),
        ])
