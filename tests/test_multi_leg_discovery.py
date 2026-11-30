"""Multi-leg discovery: a profitable 4-leg route through two hubs must be found and priced.

IRT -> BTC -> USDT -> DOGE -> IRT, every market touches a hub (policy-permitted).
Prices are synthetic and chosen so the loop is profitable with zero fees.
"""
from decimal import Decimal as D

from luna.cycle_pricing import MarketSpec
from luna.cycles import ConversionEdge, find_cycles
from luna.market_constraints import MarketConstraints
from luna.orderbook import Level, OrderBook
from luna.stepped_pricing import price_cycle_stepped

MARKETS = {
    "BTCIRT": MarketSpec("BTCIRT", "BTC", "IRT", D("0")),
    "BTCUSDT": MarketSpec("BTCUSDT", "BTC", "USDT", D("0")),
    "DOGEUSDT": MarketSpec("DOGEUSDT", "DOGE", "USDT", D("0")),
    "DOGEIRT": MarketSpec("DOGEIRT", "DOGE", "IRT", D("0")),
}
RULE = MarketConstraints(D("0.0001"), D("0.001"), D("0.001"), D("0.01"))

def books():
    big = D("100000")
    return {
        "BTCIRT": OrderBook("BTCIRT", (Level(D("99"), big),), (Level(D("100"), big),), 1, 1),
        "BTCUSDT": OrderBook("BTCUSDT", (Level(D("1.05"), big),), (Level(D("1.06"), big),), 1, 1),
        "DOGEUSDT": OrderBook("DOGEUSDT", (Level(D("0.09"), big),), (Level(D("0.1"), big),), 1, 1),
        "DOGEIRT": OrderBook("DOGEIRT", (Level(D("10.5"), big),), (Level(D("10.6"), big),), 1, 1),
    }

def edges():
    return [
        ConversionEdge("IRT", "BTC", "BTCIRT"),
        ConversionEdge("BTC", "USDT", "BTCUSDT"),
        ConversionEdge("USDT", "DOGE", "DOGEUSDT"),
        ConversionEdge("DOGE", "IRT", "DOGEIRT"),
    ]

def test_four_leg_route_is_discovered_from_irr_origin():
    cycles = {c.origin: c for c in find_cycles(edges(), min_legs=4, max_legs=5)}
    assert cycles["IRT"].assets == ("IRT", "BTC", "USDT", "DOGE", "IRT")
    assert len(cycles["IRT"].edges) == 4

def test_four_leg_profitable_route_is_priced_positive():
    cycle = {c.origin: c for c in find_cycles(edges(), min_legs=4, max_legs=5)}["IRT"]
    quote = price_cycle_stepped(cycle, D("1000"), MARKETS, books(), {m: RULE for m in MARKETS})
    assert len(quote.quote.legs) == 4
    assert quote.quote.final_amount > D("1000")

def test_four_leg_route_passes_hub_policy():
    from luna.market_policy import apply_market_policy
    result = apply_market_policy(MARKETS.values())
    assert len(result.permitted) == 4 and not result.rejected
