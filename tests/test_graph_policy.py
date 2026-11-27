from decimal import Decimal

from luna.cycle_pricing import MarketSpec
from luna.graph_builder import build_conversion_edges

# Anchor assets restrict cycle origins; graph_builder admits all validated pairs.
def test_intermediate_to_intermediate_market_contributes_both_directions():
    markets = [MarketSpec("BTCBNB", "BTC", "BNB", Decimal("0"))]
    edges = {(e.source_asset, e.target_asset) for e in build_conversion_edges(markets)}
    assert edges == {("BNB", "BTC"), ("BTC", "BNB")}

def test_hub_market_produces_both_directions():
    markets = [MarketSpec("BTCUSDT", "BTC", "USDT", Decimal("0"))]
    edges = {(e.source_asset, e.target_asset) for e in build_conversion_edges(markets)}
    assert edges == {("USDT", "BTC"), ("BTC", "USDT")}
