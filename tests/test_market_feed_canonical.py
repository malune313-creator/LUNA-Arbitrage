from decimal import Decimal as D

from luna.market_constraints import MarketConstraints
from luna.market_registry import MarketMetadata, MarketRegistry
from luna.mvp.feed import markets_for_registry
from luna.orderbook import Level, OrderBook


def book(symbol):
    return OrderBook(symbol, (Level(D("99"), D("1")),), (Level(D("100"), D("1")),),
                     1700000000000, 1700000000100)


def metadata(**overrides):
    values = dict(
        symbol="BTCIRT", base_asset="BTC", quote_asset="IRT",
        is_spot=True, is_active=True, fee_rate=D("0.0035"),
        price_tick=D("1"), quantity_step=D("0.001"),
        min_quantity=D("0.001"), min_notional=D("3000000"),
        source="operator-reviewed Nobitex market catalog",
        fee_asset="OUTPUT", fee_source="NOBITEX_GET_USERS_PROFILE + operator fee-asset verification",
        fee_observed_ms=1700000000000, fee_profile_id="profile-42",
        quote_unit="RLS",
    )
    values.update(overrides)
    return MarketMetadata(**values)


def test_market_feed_uses_only_explicit_metadata_and_normalizes_books():
    item = metadata()
    rules = {"BTCIRT": MarketConstraints(D("1"), D("0.001"), D("0.001"), D("3000000"))}
    specs, constraints, books = markets_for_registry(
        {"BTCIRT": book("BTCIRT")}, MarketRegistry([item]),
        source="REST_SNAPSHOT", verified_rules=rules,
    )
    assert specs["BTCIRT"].fee_rate == D("0.0035")
    assert specs["BTCIRT"].fee_source.startswith("NOBITEX_GET_USERS_PROFILE")
    assert constraints["BTCIRT"] == rules["BTCIRT"]
    assert books["BTCIRT"].exchange == "nobitex"
    assert books["BTCIRT"].base_asset == "BTC"
    assert books["BTCIRT"].quote_asset == "IRT"
    assert books["BTCIRT"].source == "REST_SNAPSHOT"


def test_market_feed_blocks_unknown_fee_asset_or_missing_fee_provenance():
    rules = {"BTCIRT": MarketConstraints(D("1"), D("0.001"), D("0.001"), D("3000000"))}
    for item in (metadata(fee_asset=None), metadata(fee_asset="QUOTE"),
                 metadata(fee_source=None), metadata(fee_rate=None)):
        specs, constraints, books = markets_for_registry(
            {"BTCIRT": book("BTCIRT")}, MarketRegistry([item]),
            source="REST_SNAPSHOT", verified_rules=rules,
        )
        assert specs == {} and constraints == {} and books == {}


def test_market_feed_blocks_mismatched_constraints():
    rules = {"BTCIRT": MarketConstraints(D("2"), D("0.001"), D("0.001"), D("3000000"))}
    specs, constraints, books = markets_for_registry(
        {"BTCIRT": book("BTCIRT")}, MarketRegistry([metadata()]),
        source="REST_SNAPSHOT", verified_rules=rules,
    )
    assert specs == {} and constraints == {} and books == {}
