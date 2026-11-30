from decimal import Decimal
import pytest
from luna.portfolio import (InsufficientAvailableBalance, PaperPortfolio, ReservationConflict, RiskAdmissionHold, RiskAdmissionRejected)
from luna.risk import RiskPolicy

D = Decimal

def test_reservation_reduces_available_balance_and_release_restores_it(tmp_path):
    portfolio=PaperPortfolio(tmp_path/"paper.db")
    portfolio.set_balance("IRT",D("1000"))
    portfolio.reserve("opp-1","IRT",D("250"))
    assert portfolio.available_balance("IRT")==D("750")
    portfolio.release("opp-1")
    assert portfolio.available_balance("IRT")==D("1000")

def test_insufficient_balance_rejected(tmp_path):
    portfolio=PaperPortfolio(tmp_path/"paper.db"); portfolio.set_balance("IRT",D("100"))
    with pytest.raises(InsufficientAvailableBalance): portfolio.reserve("opp-1","IRT",D("101"))

def test_identical_active_reservation_is_idempotent(tmp_path):
    portfolio=PaperPortfolio(tmp_path/"paper.db"); portfolio.set_balance("IRT",D("100"))
    portfolio.reserve("opp-1","IRT",D("20")); portfolio.reserve("opp-1","IRT",D("20"))
    assert portfolio.available_balance("IRT")==D("80")

def test_reused_id_with_different_payload_rejected(tmp_path):
    portfolio=PaperPortfolio(tmp_path/"paper.db"); portfolio.set_balance("IRT",D("100"))
    portfolio.reserve("opp-1","IRT",D("20"))
    with pytest.raises(ReservationConflict): portfolio.reserve("opp-1","IRT",D("30"))

def test_cannot_lower_balance_below_active_reservations(tmp_path):
    portfolio=PaperPortfolio(tmp_path/"paper.db"); portfolio.set_balance("IRT",D("100"))
    portfolio.reserve("opp-1","IRT",D("80"))
    with pytest.raises(InsufficientAvailableBalance): portfolio.set_balance("IRT",D("50"))

def test_reservation_survives_reopening_database(tmp_path):
    path=tmp_path/"paper.db"; p=PaperPortfolio(path); p.set_balance("IRT",D("100")); p.reserve("opp-1","IRT",D("25"))
    reopened=PaperPortfolio(path); assert reopened.available_balance("IRT")==D("75")

def test_multi_asset_reservation_is_atomic_and_release_restores_all(tmp_path):
    p=PaperPortfolio(tmp_path/"paper.db")
    p.set_balance("IRT",D("1000")); p.set_balance("BTC",D("2")); p.set_balance("ETH",D("5"))
    p.reserve_many("cycle-1", {"IRT":D("300"),"BTC":D("0.5"),"ETH":D("1.25")})
    assert p.available_balance("IRT")==D("700")
    assert p.available_balance("BTC")==D("1.5")
    assert p.available_balance("ETH")==D("3.75")
    p.release_many("cycle-1")
    assert p.available_balance("IRT")==D("1000")
    assert p.available_balance("BTC")==D("2")
    assert p.available_balance("ETH")==D("5")

def test_multi_asset_reservation_rolls_back_every_asset_on_failure(tmp_path):
    p=PaperPortfolio(tmp_path/"paper.db")
    p.set_balance("IRT",D("1000")); p.set_balance("BTC",D("1"))
    with pytest.raises(InsufficientAvailableBalance):
        p.reserve_many("cycle-fail", {"IRT":D("200"),"BTC":D("2")})
    assert p.available_balance("IRT")==D("1000")
    assert p.available_balance("BTC")==D("1")

def test_multi_asset_batch_idempotency_and_conflict(tmp_path):
    p=PaperPortfolio(tmp_path/"paper.db")
    p.set_balance("IRT",D("1000")); p.set_balance("BTC",D("2"))
    payload={"IRT":D("100"),"BTC":D("0.25")}
    p.reserve_many("cycle-1",payload); p.reserve_many("cycle-1",payload)
    assert p.available_balance("IRT")==D("900")
    with pytest.raises(ReservationConflict):
        p.reserve_many("cycle-1", {"IRT":D("100"),"BTC":D("0.5")})
    p.release_many("cycle-1")
    with pytest.raises(ReservationConflict):
        p.reserve_many("cycle-1",payload)

def test_single_and_multi_asset_reservations_share_balance_limits(tmp_path):
    p=PaperPortfolio(tmp_path/"paper.db")
    p.set_balance("IRT",D("100"))
    p.reserve("single", "IRT", D("40"))
    with pytest.raises(InsufficientAvailableBalance):
        p.reserve_many("batch", {"IRT":D("61")})
    assert p.available_balance("IRT")==D("60")

def test_risk_check_and_multi_asset_reservation_are_one_atomic_operation(tmp_path):
    p=PaperPortfolio(tmp_path/"paper.db")
    p.set_balance("IRT",D("1000")); p.set_balance("BTC",D("2"))
    policy=RiskPolicy(max_cycle_capital=D("500"), max_total_capital=D("900"),
        max_open_cycles=2, accounting_asset="IRT", max_asset_exposure={"IRT":D("800"),"BTC":D("1.5")})
    p.reserve_many_with_risk("cycle-1", {"IRT":D("300"),"BTC":D("0.5")}, policy)
    assert p.available_balance("IRT")==D("700")
    assert p.available_balance("BTC")==D("1.5")

def test_risk_rejection_does_not_reserve_any_asset(tmp_path):
    p=PaperPortfolio(tmp_path/"paper.db")
    p.set_balance("IRT",D("1000")); p.set_balance("BTC",D("2"))
    policy=RiskPolicy(max_cycle_capital=D("100"), max_total_capital=D("900"),
        max_open_cycles=2, accounting_asset="IRT", max_asset_exposure={"IRT":D("800"),"BTC":D("1.5")})
    with pytest.raises(RiskAdmissionRejected):
        p.reserve_many_with_risk("cycle-1", {"IRT":D("300"),"BTC":D("0.5")}, policy)
    assert p.available_balance("IRT")==D("1000")
    assert p.available_balance("BTC")==D("2")

def test_missing_asset_risk_limit_holds_without_reserving(tmp_path):
    p=PaperPortfolio(tmp_path/"paper.db")
    p.set_balance("DOGE",D("100"))
    policy=RiskPolicy(max_cycle_capital=D("100"), max_total_capital=D("500"),
        max_open_cycles=2, accounting_asset="IRT", max_asset_exposure={"IRT":D("500")})
    with pytest.raises(RiskAdmissionHold):
        p.reserve_many_with_risk("cycle-1", {"IRT":D("10"),"DOGE":D("10")}, policy)
    assert p.available_balance("DOGE")==D("100")

def test_risk_admission_counts_existing_active_batches(tmp_path):
    p=PaperPortfolio(tmp_path/"paper.db")
    p.set_balance("IRT",D("1000"))
    policy=RiskPolicy(max_cycle_capital=D("500"), max_total_capital=D("900"),
        max_open_cycles=1, accounting_asset="IRT", max_asset_exposure={"IRT":D("900")})
    p.reserve_many_with_risk("cycle-1", {"IRT":D("100")}, policy)
    with pytest.raises(RiskAdmissionRejected):
        p.reserve_many_with_risk("cycle-2", {"IRT":D("100")}, policy)
    assert p.available_balance("IRT")==D("900")

def test_settlement_applies_signed_deltas_and_closes_batch(tmp_path):
    p=PaperPortfolio(tmp_path/"paper.db")
    p.set_balance("IRT",D("1000")); p.set_balance("BTC",D("2"))
    p.reserve_many("cycle-1",{"IRT":D("300"),"BTC":D("0.5")})
    p.settle_many("cycle-1","settle-1",{"IRT":D("20"),"BTC":D("-0.5")})
    assert p.available_balance("IRT")==D("1020")
    assert p.available_balance("BTC")==D("1.5")
    with pytest.raises(ReservationConflict):
        p.settle_many("cycle-1","settle-2",{"IRT":D("20")})

def test_settlement_is_idempotent_only_for_identical_payload(tmp_path):
    p=PaperPortfolio(tmp_path/"paper.db")
    p.set_balance("IRT",D("100")); p.reserve_many("c1",{"IRT":D("20")})
    p.settle_many("c1","s1",{"IRT":D("5")})
    p.settle_many("c1","s1",{"IRT":D("5")})
    assert p.available_balance("IRT")==D("105")
    with pytest.raises(ReservationConflict):
        p.settle_many("c1","s1",{"IRT":D("6")})

def test_settlement_rolls_back_if_it_impairs_another_reservation(tmp_path):
    p=PaperPortfolio(tmp_path/"paper.db")
    p.set_balance("IRT",D("100"))
    p.reserve_many("cycle-1",{"IRT":D("30")})
    p.reserve_many("cycle-2",{"IRT":D("40")})
    with pytest.raises(InsufficientAvailableBalance):
        p.settle_many("cycle-1","s1",{"IRT":D("-70")})
    assert p.available_balance("IRT")==D("30")
    p.settle_many("cycle-1","s2",{"IRT":D("-20")})
    assert p.available_balance("IRT")==D("40")

def test_settlement_failure_does_not_release_reservation(tmp_path):
    p=PaperPortfolio(tmp_path/"paper.db")
    p.set_balance("IRT",D("100")); p.reserve_many("c1",{"IRT":D("50")})
    with pytest.raises(InsufficientAvailableBalance):
        p.settle_many("c1","s1",{"DOGE":D("1")})
    assert p.available_balance("IRT")==D("50")
