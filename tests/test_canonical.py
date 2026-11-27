from decimal import Decimal as D
import pytest

from luna.canonical import CanonicalMarket, MarketStatus, normalize_book_set
from luna.orderbook import Level, OrderBook


def market(**kw):
    values = dict(exchange="nobitex", symbol="BTCIRT", base_asset="BTC",
        quote_asset="IRT", quote_unit="RLS", status=MarketStatus.ACTIVE,
        price_tick=D("1"), quantity_step=D("0.001"), min_quantity=D("0.001"),
        min_notional=D("3000000"), fee_rate=D("0.0035"), fee_asset="OUTPUT",
        fee_source="operator-confirmed profile snapshot", fee_observed_ms=1700000000000,
        fee_profile_id="profile-42", price_precision=D("2"), amount_precision=D("6"),
        source="operator-verified market catalog")
    values.update(kw)
    return CanonicalMarket(**values)


def book(symbol="BTCIRT"):
    return OrderBook(symbol, (Level(D("99"), D("1")),), (Level(D("100"), D("1")),),
        1700000000000, 1700000000100)


def test_normalization_preserves_symbol_assets_units_timestamps_and_provenance():
    result = normalize_book_set({"BTCIRT": book()}, {"BTCIRT": market()}, source="REST_SNAPSHOT")
    item = result["BTCIRT"]
    assert item.exchange == "nobitex"
    assert item.symbol == "BTCIRT"
    assert item.base_asset == "BTC"
    assert item.quote_asset == "IRT"
    assert item.quote_unit == "RLS"
    assert item.exchange_ts_ms == 1700000000000
    assert item.received_ts_ms == 1700000000100
    assert item.source == "REST_SNAPSHOT"
    assert item.integrity == "VALID"


def test_unknown_or_inactive_market_is_not_normalized():
    result = normalize_book_set({"BTCIRT": book()}, {"BTCIRT": market(status=MarketStatus.UNKNOWN)},
                                source="REST_SNAPSHOT")
    assert result == {}


def test_symbol_mismatch_is_rejected():
    with pytest.raises(ValueError, match="symbol mismatch"):
        normalize_book_set({"ETHIRT": book("ETHIRT")}, {"ETHIRT": market()}, source="REST_SNAPSHOT")
