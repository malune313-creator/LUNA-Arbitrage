"""Regression: discover() must honor config.hubs when building the graph (found on real IRT data)."""
from decimal import Decimal as D

from luna.cycle_pricing import MarketSpec
from luna.discovery import DiscoveryConfig, discover, plan_best
from luna.market_constraints import MarketConstraints
from luna.orderbook import Level, OrderBook
from luna.paper_ledger import PaperLedger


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


def test_default_hub_discovers_irt_markets():
    result = discover(_markets(), _books(), _constraints(), DiscoveryConfig())
    assert result.cycles_considered > 0


def test_default_max_legs_is_four_under_two_hub_policy():
    import pytest
    from luna.discovery import DiscoveryConfig
    assert DiscoveryConfig().max_legs == 4
    with pytest.raises(ValueError, match="<= 4"):
        DiscoveryConfig(max_legs=5)


def test_five_leg_cycle_requires_a_listed_intermediate_pair(tmp_path):
    pairs = {
        "BTCIRT": ("BTC", "IRT"),
        "ETHBTC": ("ETH", "BTC"),
        "ETHUSDT": ("ETH", "USDT"),
        "DOGEUSDT": ("DOGE", "USDT"),
        "DOGEIRT": ("DOGE", "IRT"),
    }
    markets = {
        symbol: MarketSpec(symbol, base, quote, D("0"))
        for symbol, (base, quote) in pairs.items()
    }
    books = {
        symbol: OrderBook(
            symbol,
            (Level(D("2") if symbol == "DOGEIRT" else D("1"), D("20000")),),
            (Level(D("3") if symbol == "DOGEIRT" else D("1.01"), D("20000")),),
            1000,
            1000,
        )
        for symbol in pairs
    }
    rule = MarketConstraints(D("0.01"), D("0.01"), D("0"), D("0"))
    rules = dict.fromkeys(pairs, rule)
    config = DiscoveryConfig(
        min_legs=5,
        max_legs=5,
        origins=frozenset({"IRT"}),
        allow_cross_pairs=True,
    )
    route_id = "IRT>BTC@BTCIRT|BTC>ETH@ETHBTC|ETH>USDT@ETHUSDT|USDT>DOGE@DOGEUSDT|DOGE>IRT@DOGEIRT"
    result = discover(markets, books, rules, config)
    assert any(route.route_id == route_id for route in result.priced)
    assert "ETHBTC" in discover(markets, books, rules).policy_rejected_markets
    # Restrict the last leg so a profitable cycle cannot use the entire allocation.
    books["DOGEIRT"] = OrderBook(
        "DOGEIRT", (Level(D("2"), D("50")),), (Level(D("3"), D("20000")),), 1000, 1000
    )
    opening = D("100")
    sized_config = DiscoveryConfig(
        min_legs=5,
        max_legs=5,
        origins=frozenset({"IRT"}),
        allow_cross_pairs=True,
        size_bounds={"IRT": (D("1"), opening)},
    )
    sized = discover(markets, books, rules, sized_config, now_ms=1000, max_book_age_ms=5000)
    route, = plan_best(sized, {"IRT": opening}, per_origin_slots={"IRT": 1})
    assert route.route_id == route_id
    assert D("1") <= route.best_amount <= route.capacity < opening
    assert route.net_profit > 0

    ledger = PaperLedger.fresh()
    opening_balance = ledger.balance("IRT")
    ledger.apply_plan((route,), ts=1000)
    path = tmp_path / "ledger.json"
    ledger.save(path)
    restored = PaperLedger.load(path)
    assert restored.balance("IRT") == opening_balance + route.net_profit
    assert restored.realized("IRT") == route.net_profit
    assert len(restored.trades) == 1
    assert restored.trades[0]["route_id"] == route_id

    del markets["ETHBTC"]
    assert discover(markets, books, rules, config).cycles_considered == 0
