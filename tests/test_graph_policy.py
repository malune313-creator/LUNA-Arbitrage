from decimal import Decimal

from luna.cycle_pricing import MarketSpec
from luna.graph_builder import build_conversion_edges

# R1 closed: graph_builder enforces the two-hub policy.
def test_intermediate_to_intermediate_market_is_rejected():
    markets = [MarketSpec("BTCBNB", "BTC", "BNB", Decimal("0"))]
    edges = build_conversion_edges(markets)
    assert edges == ()

def test_hub_market_produces_both_directions():
    markets = [MarketSpec("BTCUSDT", "BTC", "USDT", Decimal("0"))]
    edges = {(e.source_asset, e.target_asset) for e in build_conversion_edges(markets)}
    assert edges == {("USDT", "BTC"), ("BTC", "USDT")}
