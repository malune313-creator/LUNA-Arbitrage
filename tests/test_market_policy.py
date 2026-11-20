from decimal import Decimal

from luna.cycle_pricing import MarketSpec
from luna.market_policy import apply_market_policy, is_permitted_market

def m(symbol, base, quote):
    return MarketSpec(symbol, base, quote, Decimal("0"))

def test_hub_to_intermediate_is_permitted():
    assert is_permitted_market(m("BTCUSDT", "BTC", "USDT"))
    assert is_permitted_market(m("BTCIRR", "BTC", "IRR"))

def test_hub_to_hub_is_permitted():
    assert is_permitted_market(m("USDTIRR", "USDT", "IRR"))

def test_intermediate_to_intermediate_is_rejected():
    assert not is_permitted_market(m("BTCBNB", "BTC", "BNB"))

def test_apply_policy_partitions_markets():
    result = apply_market_policy([m("BTCUSDT", "BTC", "USDT"), m("BTCBNB", "BTC", "BNB")])
    assert [x.symbol for x in result.permitted] == ["BTCUSDT"]
    assert [x.symbol for x in result.rejected] == ["BTCBNB"]

def test_custom_hub_set_and_empty_rejection():
    import pytest
    assert is_permitted_market(m("BTCBNB", "BTC", "BNB"), hubs={"BNB"})
    with pytest.raises(ValueError):
        is_permitted_market(m("BTCUSDT", "BTC", "USDT"), hubs=set())
