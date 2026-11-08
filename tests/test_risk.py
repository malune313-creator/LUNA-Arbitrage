from decimal import Decimal
import pytest
from luna.risk import RiskDecision, RiskPolicy, evaluate_reservation_risk
D = Decimal

def policy(**overrides):
    values=dict(max_cycle_capital=D("1000"), max_total_capital=D("2500"),
        max_open_cycles=3, accounting_asset="IRR", max_asset_exposure={"IRR":D("2000"),"BTC":D("2"),"ETH":D("10")})
    values.update(overrides)
    return RiskPolicy(**values)

def test_accepts_candidate_within_all_explicit_limits():
    result=evaluate_reservation_risk({"IRR":D("300"),"BTC":D("0.2")},
        {"IRR":D("500"),"BTC":D("0.5")},1,policy())
    assert result.decision is RiskDecision.ACCEPT
    assert result.reason_codes == ()

def test_rejects_cycle_cap_and_reports_stable_reason():
    result=evaluate_reservation_risk({"IRR":D("1200")},{},0,policy())
    assert result.decision is RiskDecision.REJECT
    assert "MAX_CYCLE_CAPITAL_EXCEEDED" in result.reason_codes

def test_rejects_aggregate_cap():
    result=evaluate_reservation_risk({"IRR":D("300")},{"IRR":D("2300")},0,policy())
    assert "MAX_TOTAL_CAPITAL_EXCEEDED" in result.reason_codes

def test_rejects_asset_exposure_cap():
    result=evaluate_reservation_risk({"IRR":D("10"),"BTC":D("0.4")},{"IRR":D("0"),"BTC":D("1.8")},0,policy())
    assert "MAX_ASSET_EXPOSURE_EXCEEDED:BTC" in result.reason_codes

def test_rejects_when_active_cycle_limit_reached():
    result=evaluate_reservation_risk({"IRR":D("10")},{},3,policy())
    assert "MAX_OPEN_CYCLES_REACHED" in result.reason_codes

def test_missing_policy_returns_hold():
    result=evaluate_reservation_risk({"IRR":D("10")},{},0,None)
    assert result.decision is RiskDecision.HOLD
    assert result.reason_codes == ("RISK_POLICY_MISSING",)

def test_missing_asset_limit_returns_hold():
    result=evaluate_reservation_risk({"IRR":D("10"),"DOGE":D("10")},{},0,policy())
    assert result.decision is RiskDecision.HOLD
    assert result.reason_codes == ("ASSET_LIMIT_MISSING:DOGE",)

def test_invalid_exposure_rejected_as_input_error():
    with pytest.raises(ValueError):
        evaluate_reservation_risk({"IRR":D("-1")},{},0,policy())

def test_policy_requires_explicit_positive_limits():
    with pytest.raises(ValueError):
        policy(max_total_capital=D("0"))

def test_missing_accounting_asset_returns_hold():
    result=evaluate_reservation_risk({"BTC":D("0.2")},{},0,policy())
    assert result.decision is RiskDecision.HOLD
    assert result.reason_codes == ("ACCOUNTING_ASSET_RESERVATION_MISSING",)
