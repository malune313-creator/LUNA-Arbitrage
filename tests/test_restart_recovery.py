"""I2: state survives a process restart mid-cycle and in-flight reservations stay reserved.

Simulates a restart by discarding the store objects and reopening the same SQLite file.
"""
from decimal import Decimal as D

from luna.cycle_state import CycleState, PaperCycleStore
from luna.portfolio import PaperPortfolio


def test_cycle_mid_flight_survives_restart(tmp_path):
    db = tmp_path / "cycles.db"
    store = PaperCycleStore(db)
    store.create("c1", "o1", "r1")
    store.transition("c1", "e1", CycleState.RESERVED, expected_version=0)
    store.transition("c1", "e2", CycleState.RUNNING, expected_version=1)
    store.transition("c1", "e3", CycleState.PARTIALLY_FILLED, expected_version=2, details={"filled": "0.25"})
    del store  # restart

    reopened = PaperCycleStore(db)
    snap = reopened.get("c1")
    assert snap.state is CycleState.PARTIALLY_FILLED
    assert [e[2] for e in reopened.events("c1")] == ["RESERVED", "RUNNING", "PARTIALLY_FILLED"]
    # A resumed writer must use the persisted version; a stale one is rejected.
    reopened.transition("c1", "e4", CycleState.RUNNING, expected_version=3)
    assert reopened.get("c1").version == snap.version + 1


def test_replayed_event_after_restart_is_idempotent(tmp_path):
    db = tmp_path / "cycles.db"
    store = PaperCycleStore(db)
    store.create("c1", "o1", "r1")
    store.transition("c1", "e1", CycleState.RESERVED, expected_version=0)
    del store

    reopened = PaperCycleStore(db)
    # Same event id and target after restart must not create a second transition.
    replay = reopened.transition("c1", "e1", CycleState.RESERVED, expected_version=0)
    assert replay.state is CycleState.RESERVED
    assert [e[2] for e in reopened.events("c1")] == ["RESERVED"]


def test_portfolio_reservation_survives_restart(tmp_path):
    db = tmp_path / "portfolio.db"
    pf = PaperPortfolio(db)
    pf.set_balance("IRR", D("1000"))
    pf.reserve("r1", "IRR", D("400"))
    del pf

    reopened = PaperPortfolio(db)
    assert reopened.available_balance("IRR") == D("600")
    reopened.release("r1")
    assert reopened.available_balance("IRR") == D("1000")
