from decimal import Decimal as D

from luna.mvp.feed import markets_for
from luna.orderbook import Level, OrderBook


def _book(symbol):
    return OrderBook(symbol, (Level(D("2"), D("1")),), (Level(D("3"), D("1")),), 1, 1)


def test_each_market_takes_the_taker_fee_of_its_quote_hub():
    books = {"BTCIRT": _book("BTCIRT"), "ETHUSDT": _book("ETHUSDT")}
    markets, _ = markets_for(books, D("0.0025"), D("0.0013"))
    assert markets["BTCIRT"].fee_rate == D("0.0025")
    assert markets["ETHUSDT"].fee_rate == D("0.0013")


def test_markets_quoted_in_other_assets_are_dropped():
    markets, constraints = markets_for({"XRPBTC": _book("XRPBTC")}, D("0.0025"), D("0.0013"))
    assert markets == {} and constraints == {}
