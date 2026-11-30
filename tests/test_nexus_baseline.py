"""Synthetic NEXUS comparison baseline from main at 99b545d48d6df2a33537aed0ca9b96a51f1bf7ae.

Uses the existing MarketConstraints inputs. The fixture does not establish
Nobitex market eligibility or profitability.
"""

from dataclasses import replace
from decimal import Decimal as D

from luna.cycle_pricing import MarketSpec
from luna.cycles import ConversionEdge, find_cycles
from luna.orderbook import Level, OrderBook
from luna.paper_runner import run_paper_session
from test_paper_runner import FRESH, LIQ
from test_stepped_pricing import fixture


def test_nexus_three_leg_paper_baseline():
    cycle, markets, books, rules = fixture()

    def evaluate(now_ms):
        report = run_paper_session(
            (cycle,),
            markets,
            books,
            rules,
            initial_amounts={"IRT": D("1000")},
            freshness_policy=FRESH,
            liquidity_policy=LIQ,
            now_ms=now_ms,
            ungated=True,
        )
        decision, = report.decisions
        return decision

    decision = evaluate(10000)
    assert decision.route_id == "IRT>BTC@BTCIRT|BTC>USDT@BTCUSDT|USDT>IRT@USDTIRT"
    assert decision.accepted
    assert decision.reason == "ACCEPTED"

    quote = decision.quote
    assert quote is not None
    # Until OrderBook has a book ID, identify these fixture inputs by symbol and both times.
    assert tuple(
        (leg.market, books[leg.market].exchange_timestamp_ms, books[leg.market].received_timestamp_ms)
        for leg in quote.legs
    ) == (("BTCIRT", 9900, 9900), ("BTCUSDT", 9900, 9900), ("USDTIRT", 9900, 9900))
    assert tuple(leg.input_amount for leg in quote.legs) == (D("1000"), D("9.982"), D("9.983"))
    assert tuple(leg.net_output for leg in quote.legs) == (
        D("9.9820065"),
        D("9.98399290630"),
        D("1002.78985425"),
    )
    assert quote.initial_amount == D("1000")
    assert quote.final_amount == D("1002.78985425")
    assert quote.net_profit == D("2.78985425")
    assert decision.residuals == {
        "BTC": D("0.0000065"),
        "IRT": D("0.0676042"),
        "USDT": D("0.00099290630"),
    }

    stale = evaluate(70000)
    assert stale.route_id == decision.route_id
    assert not stale.accepted
    assert stale.reason == "STALE_OR_SKEWED"
    assert stale.quote is None


def test_nexus_four_leg_paper_baseline():
    triangle, markets, books, rules = fixture()
    edges = triangle.edges[:2] + (
        ConversionEdge("USDT", "ETH", "ETHUSDT"),
        ConversionEdge("ETH", "IRT", "ETHIRT"),
    )
    for symbol, quote_asset, bid, ask in (
        ("ETHUSDT", "USDT", "0.99", "1"),
        ("ETHIRT", "IRT", "101", "102"),
    ):
        markets[symbol] = MarketSpec(symbol, "ETH", quote_asset, D("0"))
        rules[symbol] = rules["BTCIRT"]
        books[symbol] = OrderBook(
            symbol,
            (Level(D(bid), D("50")),),
            (Level(D(ask), D("50")),),
            9900,
            9900,
        )

    cycles = find_cycles(reversed(edges), min_legs=4, max_legs=4, starts=("IRT",))

    def evaluate():
        report = run_paper_session(
            cycles,
            markets,
            books,
            rules,
            initial_amounts={"IRT": D("1000")},
            freshness_policy=FRESH,
            liquidity_policy=LIQ,
            now_ms=10000,
            ungated=True,
        )
        decision, = report.decisions
        return decision

    decision = evaluate()
    assert decision.route_id == "IRT>BTC@BTCIRT|BTC>USDT@BTCUSDT|USDT>ETH@ETHUSDT|ETH>IRT@ETHIRT"
    assert decision.accepted
    assert decision.reason == "ACCEPTED"
    quote = decision.quote
    assert quote is not None
    assert tuple(leg.market for leg in quote.legs) == ("BTCIRT", "BTCUSDT", "ETHUSDT", "ETHIRT")
    assert tuple(leg.input_amount for leg in quote.legs) == (
        D("1000"), D("9.982"), D("9.98399290630"), D("9.983"),
    )
    assert tuple(leg.net_output for leg in quote.legs) == (
        D("9.9820065"), D("9.98399290630"), D("9.983"), D("1008.283"),
    )
    assert quote.net_profit == D("8.283")
    assert decision.residuals == {
        "BTC": D("0.0000065"),
        "IRT": D("0.0676042"),
        "USDT": D("0.00099290630"),
    }

    books["ETHIRT"] = replace(
        books["ETHIRT"], exchange_timestamp_ms=8000, received_timestamp_ms=8000
    )
    stale = evaluate()
    assert stale.route_id == decision.route_id
    assert not stale.accepted
    assert stale.reason == "STALE_OR_SKEWED"
    assert stale.quote is None
