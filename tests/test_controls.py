from decimal import Decimal as D

import pytest

from luna.controls import PnlLedger, RunControls, consecutive_failures, read_audit
from luna.cycle_state import CycleState, PaperCycleStore
from luna.risk_controls import AuditLog, ControlConfig, HaltStore

def cfg(kill="/nonexistent/STOP"):
    return ControlConfig(D("0.01"), D("100"), 2, kill)

def controls(tmp_path, realized=D("0"), failures=0, kill="/nonexistent/STOP"):
    return RunControls(cfg(kill), HaltStore(tmp_path / "halt.db"), AuditLog(tmp_path / "audit.jsonl"), realized, failures)

def test_pnl_ledger_is_idempotent_and_sums_per_day(tmp_path):
    led = PnlLedger(tmp_path / "pnl.db")
    led.record("s1", "2026-11-20", "IRT", D("10.5"))
    led.record("s1", "2026-11-20", "IRT", D("10.5"))  # same payload: no-op
    led.record("s2", "2026-11-20", "IRT", D("-3"))
    led.record("s3", "2026-11-21", "IRT", D("99"))
    assert led.realized_on("2026-11-20", "IRT") == D("7.5")
    with pytest.raises(ValueError):
        led.record("s1", "2026-11-20", "IRT", D("1"))
    with pytest.raises(ValueError):
        led.record("s4", "2026-11-20", "IRT", D("NaN"))

def test_failure_streak_counts_trailing_terminal_failures(tmp_path):
    store = PaperCycleStore(tmp_path / "c.db")
    store.create("a", "o", "r")
    store.transition("a", "a1", CycleState.RESERVED, expected_version=0)
    store.transition("a", "a2", CycleState.RUNNING, expected_version=1)
    store.transition("a", "a3", CycleState.FILLED, expected_version=2)
    store.transition("a", "a4", CycleState.COMPLETED, expected_version=3)
    store.create("b", "o", "r")
    store.transition("b", "b1", CycleState.REJECTED, expected_version=0)
    store.create("c", "o", "r")
    store.transition("c", "c1", CycleState.RESERVED, expected_version=0)
    store.transition("c", "c2", CycleState.RUNNING, expected_version=1)
    store.transition("c", "c3", CycleState.CANCELLED, expected_version=2)
    assert consecutive_failures(store, ["a", "b", "c"]) == 2
    assert consecutive_failures(store, ["b", "a"]) == 0

def test_in_progress_cycle_makes_streak_unknown(tmp_path):
    store = PaperCycleStore(tmp_path / "c.db")
    store.create("x", "o", "r")
    store.transition("x", "x1", CycleState.RESERVED, expected_version=0)
    assert consecutive_failures(store, ["x"]) is None

def test_gate_denies_on_missing_realized_pnl_and_audits(tmp_path):
    ctl = controls(tmp_path, realized=None)
    decision = ctl.gate("route", allocated_capital=D("1000"), net_profit=D("5"))
    assert not decision.allowed and decision.rule == "DAILY_LOSS_UNKNOWN"
    rows = read_audit(tmp_path / "audit.jsonl")
    assert rows[-1]["rule"] == "DAILY_LOSS_UNKNOWN" and rows[-1]["cycle_id"] == "route"

def test_daily_loss_halts_until_reset(tmp_path):
    ctl = controls(tmp_path, realized=D("-150"))
    assert ctl.gate("r1", allocated_capital=D("1000"), net_profit=D("5")).rule == "DAILY_LOSS_LIMIT"
    assert ctl.halts.active() is not None
    ok_ctl = controls(tmp_path, realized=D("0"))
    assert ok_ctl.gate("r2", allocated_capital=D("1000"), net_profit=D("5")).rule == "HALTED"
    ok_ctl.halts.reset("operator-1")
    assert ok_ctl.gate("r3", allocated_capital=D("1000"), net_profit=D("5")).allowed

def test_kill_switch_file_denies(tmp_path):
    stop = tmp_path / "STOP"
    stop.write_text("x")
    ctl = controls(tmp_path, kill=str(stop))
    assert ctl.gate("r", allocated_capital=D("1000"), net_profit=D("5")).rule == "KILL_SWITCH"
