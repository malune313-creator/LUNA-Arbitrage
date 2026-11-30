from decimal import Decimal

import pytest

from luna.cycles import ArbitrageCycle, ConversionEdge
from luna.cycle_pricing import MarketSpec, price_cycle
from luna.orderbook import Level, OrderBook


def book(symbol, bid, ask, bid_qty="100", ask_qty="100"):
    return OrderBook(
        symbol=symbol,
        bids=(Level(Decimal(bid), Decimal(bid_qty)),),
        asks=(Level(Decimal(ask), Decimal(ask_qty)),),
        exchange_timestamp_ms=1000,
        received_timestamp_ms=1001,
    )


def setup_cycle(fee="0.001"):
    cycle = ArbitrageCycle((
        ConversionEdge("IRT", "BTC", "BTCIRT"),
        ConversionEdge("BTC", "USDT", "BTCUSDT"),
        ConversionEdge("USDT", "IRT", "USDTIRT"),
    ))
    markets = {
        "BTCIRT": MarketSpec("BTCIRT", "BTC", "IRT", Decimal(fee)),
        "BTCUSDT": MarketSpec("BTCUSDT", "BTC", "USDT", Decimal(fee)),
        "USDTIRT": MarketSpec("USDTIRT", "USDT", "IRT", Decimal(fee)),
    }
    books = {
        "BTCIRT": book("BTCIRT", "9", "10"),
        "BTCUSDT": book("BTCUSDT", "2", "2.1"),
        "USDTIRT": book("USDTIRT", "6", "6.1"),
    }
    return cycle, markets, books


def test_cycle_pricing_reports_net_irr_profit_and_each_fee():
    cycle, markets, books = setup_cycle()
    result = price_cycle(cycle, Decimal("100"), markets, books)
    assert result.start_asset == "IRT"
    assert result.final_amount > Decimal("100")
    assert result.net_profit == result.final_amount - Decimal("100")
    assert result.roi == result.net_profit / Decimal("100")
    assert len(result.legs) == 3
    assert all(leg.fee_amount > 0 for leg in result.legs)


def test_cycle_pricing_rejects_insufficient_depth():
    cycle, markets, books = setup_cycle()
    books["BTCIRT"] = book("BTCIRT", "9", "10", ask_qty="1")
    with pytest.raises(ValueError, match="insufficient order-book depth"):
        price_cycle(cycle, Decimal("100"), markets, books)


def test_cycle_pricing_rejects_explicit_accounting_mismatch():
    cycle, markets, books = setup_cycle()
    with pytest.raises(ValueError, match="must equal"):
        price_cycle(cycle, Decimal("100"), markets, books, accounting_asset="TOMAN")


def test_cycle_pricing_defaults_to_cycle_origin():
    cycle, markets, books = setup_cycle()
    quote = price_cycle(cycle, Decimal("100"), markets, books)
    assert quote.start_asset == cycle.origin


def test_cycle_pricing_rejects_invalid_fee_rate():
    with pytest.raises(ValueError, match="fee_rate"):
        MarketSpec("X", "A", "B", Decimal("1"))


def test_cycle_pricing_rejects_missing_market_metadata():
    cycle, _, books = setup_cycle()
    with pytest.raises(ValueError, match="missing market"):
        price_cycle(cycle, Decimal("100"), {}, books)


def test_cycle_pricing_rejects_symbol_mismatch():
    cycle, markets, books = setup_cycle()
    books["BTCIRT"] = book("WRONG", "9", "10")
    with pytest.raises(ValueError, match="symbol mismatch"):
        price_cycle(cycle, Decimal("100"), markets, books)
