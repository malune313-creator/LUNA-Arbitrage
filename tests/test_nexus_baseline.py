"""Synthetic NEXUS comparison baseline from main at 99b545d48d6df2a33537aed0ca9b96a51f1bf7ae.

Uses the existing MarketConstraints inputs. The fixture does not establish
Nobitex market eligibility or profitability.
"""

from decimal import Decimal as D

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
