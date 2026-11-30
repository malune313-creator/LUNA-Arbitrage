import pytest

from luna.cycle_pricing import MarketSpec
from luna.graph_builder import build_conversion_edges
from decimal import Decimal


def market(symbol, base, quote):
    return MarketSpec(symbol, base, quote, Decimal("0.001"))


def test_each_market_creates_both_directed_conversion_edges():
    edges = build_conversion_edges([market("BTCIRT", "BTC", "IRT")])
    assert {(e.source_asset, e.target_asset) for e in edges} == {
        ("IRT", "BTC"), ("BTC", "IRT")
    }


def test_multiple_markets_create_deterministically_sorted_edges():
    markets = [market("ETHIRT", "ETH", "IRT"), market("BTCIRT", "BTC", "IRT")]
    assert build_conversion_edges(markets) == build_conversion_edges(reversed(markets))


def test_intermediate_pair_is_included_even_without_anchor_asset():
    edges = build_conversion_edges([market("BTCBNB", "BTC", "BNB")])
    assert {(e.source_asset, e.target_asset) for e in edges} == {
        ("BNB", "BTC"), ("BTC", "BNB")
    }


def test_duplicate_market_symbols_rejected():
    with pytest.raises(ValueError, match="duplicate market"):
        build_conversion_edges([
            market("BTCIRT", "BTC", "IRT"),
            market("BTCIRT", "BTC", "IRT"),
        ])
