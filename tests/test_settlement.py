from decimal import Decimal as D

from luna.controls import PnlLedger
from luna.cycle_state import CycleState, PaperCycleStore
from luna.portfolio import PaperPortfolio
from luna.settlement import settle_paper_cycle

def setup(tmp_path, irr="1000"):
    pf = PaperPortfolio(tmp_path / "pf.db")
    pf.set_balance("IRT", D(irr))
    return pf, PaperCycleStore(tmp_path / "c.db"), PnlLedger(tmp_path / "pnl.db")

def test_profitable_cycle_settles_and_records_realized_pnl(tmp_path):
    pf, cycles, ledger = setup(tmp_path)
    out = settle_paper_cycle(cycle_id="c1", route_id="r", accounting_asset="IRT", initial_amount=D("1000"),
                             final_amount=D("1060.5"), utc_day="2026-11-20", portfolio=pf, cycles=cycles, ledger=ledger)
    assert out.state is CycleState.COMPLETED and out.net_profit == D("60.5")
    assert pf.available_balance("IRT") == D("1060.5")
    assert ledger.realized_on("2026-11-20", "IRT") == D("60.5")
    assert cycles.get("c1").details == {"net_profit": "60.5"}

def test_loss_settles_and_is_recorded_negative(tmp_path):
    pf, cycles, ledger = setup(tmp_path)
    settle_paper_cycle(cycle_id="c1", route_id="r", accounting_asset="IRT", initial_amount=D("1000"),
                       final_amount=D("990"), utc_day="2026-11-20", portfolio=pf, cycles=cycles, ledger=ledger)
    assert ledger.realized_on("2026-11-20", "IRT") == D("-10")
    assert pf.available_balance("IRT") == D("990")

def test_insufficient_balance_rejects_without_moving_funds(tmp_path):
    pf, cycles, ledger = setup(tmp_path, irr="500")
    out = settle_paper_cycle(cycle_id="c1", route_id="r", accounting_asset="IRT", initial_amount=D("1000"),
                             final_amount=D("1060"), utc_day="2026-11-20", portfolio=pf, cycles=cycles, ledger=ledger)
    assert out.state is CycleState.REJECTED
    assert pf.available_balance("IRT") == D("500")
    assert ledger.realized_on("2026-11-20", "IRT") == D("0")

def test_replaying_a_terminal_cycle_is_a_noop(tmp_path):
    pf, cycles, ledger = setup(tmp_path)
    kwargs = dict(cycle_id="c1", route_id="r", accounting_asset="IRT", initial_amount=D("1000"),
                  final_amount=D("1060.5"), utc_day="2026-11-20", portfolio=pf, cycles=cycles, ledger=ledger)
    settle_paper_cycle(**kwargs)
    again = settle_paper_cycle(**kwargs)
    assert again.reason == "ALREADY_TERMINAL"
    assert pf.available_balance("IRT") == D("1060.5")
    assert ledger.realized_on("2026-11-20", "IRT") == D("60.5")

def test_restart_mid_cycle_keeps_reservation_and_state(tmp_path):
    pf, cycles, ledger = setup(tmp_path)
    cycles.create("c1", "batch:c1", "r")
    pf.reserve_many("batch:c1", {"IRT": D("1000")})
    del pf, cycles
    reopened = PaperPortfolio(tmp_path / "pf.db")
    assert reopened.available_balance("IRT") == D("0")
    assert PaperCycleStore(tmp_path / "c.db").get("c1").state is CycleState.CREATED
