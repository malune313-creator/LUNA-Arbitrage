from decimal import Decimal

import pytest

from luna.cycle_pricing import MarketSpec
from luna.graph_builder import build_conversion_edges

# Documents gap R1: the two-hub market policy is not enforced by graph_builder.
# Remove the xfail once a market policy layer rejects intermediate-to-intermediate markets.
@pytest.mark.xfail(strict=True, reason="R1: hub policy not enforced; BTC/BNB market currently yields edges")
def test_intermediate_to_intermediate_market_is_rejected():
    markets = [MarketSpec("BTCBNB", "BTC", "BNB", Decimal("0"))]
    edges = build_conversion_edges(markets)
    assert edges == ()

def test_hub_market_produces_both_directions():
    markets = [MarketSpec("BTCUSDT", "BTC", "USDT", Decimal("0"))]
    edges = {(e.source_asset, e.target_asset) for e in build_conversion_edges(markets)}
    assert edges == {("USDT", "BTC"), ("BTC", "USDT")}
