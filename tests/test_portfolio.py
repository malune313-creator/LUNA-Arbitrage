from decimal import Decimal
import pytest
from luna.portfolio import InsufficientAvailableBalance, PaperPortfolio, ReservationConflict

def test_reservation_reduces_available_balance_and_release_restores_it(tmp_path):
    portfolio=PaperPortfolio(tmp_path/"paper.db")
    portfolio.set_balance("IRR",Decimal("1000"))
    portfolio.reserve("opp-1","IRR",Decimal("250"))
    assert portfolio.available_balance("IRR")==Decimal("750")
    portfolio.release("opp-1")
    assert portfolio.available_balance("IRR")==Decimal("1000")

def test_insufficient_balance_rejected(tmp_path):
    portfolio=PaperPortfolio(tmp_path/"paper.db"); portfolio.set_balance("IRR",Decimal("100"))
    with pytest.raises(InsufficientAvailableBalance): portfolio.reserve("opp-1","IRR",Decimal("101"))

def test_identical_active_reservation_is_idempotent(tmp_path):
    portfolio=PaperPortfolio(tmp_path/"paper.db"); portfolio.set_balance("IRR",Decimal("100"))
    portfolio.reserve("opp-1","IRR",Decimal("20")); portfolio.reserve("opp-1","IRR",Decimal("20"))
    assert portfolio.available_balance("IRR")==Decimal("80")

def test_reused_id_with_different_payload_rejected(tmp_path):
    portfolio=PaperPortfolio(tmp_path/"paper.db"); portfolio.set_balance("IRR",Decimal("100"))
    portfolio.reserve("opp-1","IRR",Decimal("20"))
    with pytest.raises(ReservationConflict): portfolio.reserve("opp-1","IRR",Decimal("30"))

def test_cannot_lower_balance_below_active_reservations(tmp_path):
    portfolio=PaperPortfolio(tmp_path/"paper.db"); portfolio.set_balance("IRR",Decimal("100"))
    portfolio.reserve("opp-1","IRR",Decimal("80"))
    with pytest.raises(InsufficientAvailableBalance): portfolio.set_balance("IRR",Decimal("50"))

def test_reservation_survives_reopening_database(tmp_path):
    path=tmp_path/"paper.db"; p=PaperPortfolio(path); p.set_balance("IRR",Decimal("100")); p.reserve("opp-1","IRR",Decimal("25"))
    reopened=PaperPortfolio(path); assert reopened.available_balance("IRR")==Decimal("75")
