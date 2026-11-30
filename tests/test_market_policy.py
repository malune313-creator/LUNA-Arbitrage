from decimal import Decimal

from luna.cycle_pricing import MarketSpec
from luna.market_policy import apply_market_policy, is_permitted_market

def m(symbol, base, quote):
    return MarketSpec(symbol, base, quote, Decimal("0"))

def test_hub_to_intermediate_is_permitted():
    assert is_permitted_market(m("BTCUSDT", "BTC", "USDT"))
    assert is_permitted_market(m("BTCIRT", "BTC", "IRT"))

def test_hub_to_hub_is_permitted():
    assert is_permitted_market(m("USDTIRT", "USDT", "IRT"))

def test_intermediate_to_intermediate_is_admitted_to_graph():
    assert is_permitted_market(m("BTCBNB", "BTC", "BNB"))

def test_apply_policy_admits_anchor_and_intermediate_pairs():
    result = apply_market_policy([m("BTCUSDT", "BTC", "USDT"), m("BTCBNB", "BTC", "BNB")])
    assert [x.symbol for x in result.permitted] == ["BTCUSDT", "BTCBNB"]
    assert result.rejected == ()

def test_custom_hub_set_and_empty_rejection():
    import pytest
    assert is_permitted_market(m("BTCBNB", "BTC", "BNB"), hubs={"BNB"})
    with pytest.raises(ValueError):
        is_permitted_market(m("BTCUSDT", "BTC", "USDT"), hubs=set())


def test_default_policy_permits_real_irt_market():
    # Real Nobitex symbols quote in IRT (toman), e.g. BTCIRT. The default hub set must include IRT.
    from decimal import Decimal as D
    from luna.cycle_pricing import MarketSpec
    from luna.market_policy import apply_market_policy
    markets = [MarketSpec("BTCIRT", "BTC", "IRT", D("0")), MarketSpec("BTCUSDT", "BTC", "USDT", D("0"))]
    permitted = {m.symbol for m in apply_market_policy(markets).permitted}
    assert "BTCIRT" in permitted and "BTCUSDT" in permitted
