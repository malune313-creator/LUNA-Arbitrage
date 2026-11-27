from decimal import Decimal
import pytest
from luna.market_registry import MarketMetadata, MarketRegistry
D = Decimal

def market(**overrides):
    values = dict(symbol="BTCIRT", base_asset="BTC", quote_asset="IRT",
        is_spot=True, is_active=True, fee_rate=D("0.001"),
        price_tick=D("1"), quantity_step=D("0.00001"),
        min_quantity=D("0.0001"), min_notional=D("100000"),
        source="operator-verified fixture", fee_asset="OUTPUT", fee_source="operator-confirmed fee profile", fee_observed_ms=1700000000000)
    values.update(overrides)
    return MarketMetadata(**values)

def test_complete_active_spot_market_is_eligible():
    registry = MarketRegistry([market()])
    assert [item.symbol for item in registry.eligible()] == ["BTCIRT"]
    assert registry.pricing_specs()["BTCIRT"].fee_rate == D("0.001")
    assert registry.constraints()["BTCIRT"].quantity_step == D("0.00001")

def test_unknown_fee_or_precision_makes_market_ineligible():
    item = market(fee_rate=None, quantity_step=None)
    registry = MarketRegistry([item])
    assert registry.eligible() == ()
    assert "fee_rate" in item.missing_fields
    assert "quantity_step" in item.missing_fields
    assert registry.pricing_specs() == {}
    assert registry.constraints() == {}

def test_inactive_or_non_spot_market_is_not_eligible():
    assert not market(is_active=False).eligible
    assert not market(is_spot=False).eligible

def test_direct_conversion_rejects_unknown_fee_and_constraints():
    with pytest.raises(ValueError, match="unknown fee_rate"):
        market(fee_rate=None).to_market_spec()
    with pytest.raises(ValueError, match="unknown market constraints"):
        market(min_notional=None).to_constraints()

def test_duplicate_symbols_are_rejected():
    with pytest.raises(ValueError, match="duplicate"):
        MarketRegistry([market(), market()])

def test_invalid_fee_is_rejected():
    with pytest.raises(ValueError, match="fee_rate"):
        market(fee_rate=D("1"))
