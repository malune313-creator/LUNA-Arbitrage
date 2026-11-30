from decimal import Decimal as D
import pytest
from luna.risk_controls import AuditLog, ControlConfig, ControlConfigError, HaltStore, decide

def cfg(tmp_path, **over):
    base = dict(max_cycle_loss_ratio=D("0.005"), max_daily_loss=D("100"), max_consecutive_failures=3, kill_switch_path=str(tmp_path / "STOP"))
    base.update(over)
    return ControlConfig(**base)

def ok_inputs(**over):
    base = dict(allocated_capital=D("1000"), net_profit=D("2"), realized_today=D("-10"), consecutive_failures=0)
    base.update(over)
    return base

@pytest.fixture
def halts(tmp_path):
    h = HaltStore(tmp_path / "state.db")
    yield h
    h.close()

def test_allowed_when_all_checks_pass(tmp_path, halts):
    d = decide("c1", config=cfg(tmp_path), halts=halts, **ok_inputs())
    assert d.allowed and d.rule == "ALLOWED"

def test_kill_switch_file_blocks(tmp_path, halts):
    (tmp_path / "STOP").write_text("x")
    d = decide("c1", config=cfg(tmp_path), halts=halts, **ok_inputs())
    assert not d.allowed and d.rule == "KILL_SWITCH"

def test_missing_daily_pnl_denies(tmp_path, halts):
    d = decide("c1", config=cfg(tmp_path), halts=halts, **ok_inputs(realized_today=None))
    assert not d.allowed and d.rule == "DAILY_LOSS_UNKNOWN"

def test_daily_loss_limit_halts_and_persists(tmp_path, halts):
    d = decide("c1", config=cfg(tmp_path), halts=halts, **ok_inputs(realized_today=D("-100")))
    assert d.rule == "DAILY_LOSS_LIMIT"
    assert halts.active() is not None
    d2 = decide("c2", config=cfg(tmp_path), halts=halts, **ok_inputs())
    assert not d2.allowed and d2.rule == "HALTED"

def test_consecutive_failures_halt(tmp_path, halts):
    d = decide("c1", config=cfg(tmp_path), halts=halts, **ok_inputs(consecutive_failures=3))
    assert d.rule == "CONSECUTIVE_FAILURES"
    assert halts.active() is not None

def test_cycle_loss_limit_rejects_but_does_not_halt(tmp_path, halts):
    d = decide("c1", config=cfg(tmp_path), halts=halts, **ok_inputs(net_profit=D("-6")))
    assert d.rule == "CYCLE_LOSS_LIMIT"
    assert halts.active() is None

def test_small_loss_within_ratio_is_allowed(tmp_path, halts):
    d = decide("c1", config=cfg(tmp_path), halts=halts, **ok_inputs(net_profit=D("-4")))
    assert d.allowed

def test_missing_capital_or_profit_denies(tmp_path, halts):
    assert decide("c", config=cfg(tmp_path), halts=halts, **ok_inputs(allocated_capital=None)).rule == "CAPITAL_UNKNOWN"
    assert decide("c", config=cfg(tmp_path), halts=halts, **ok_inputs(net_profit=None)).rule == "PROFIT_UNKNOWN"

def test_reset_requires_operator_and_clears_halt(tmp_path, halts):
    halts.halt("test")
    with pytest.raises(ValueError):
        halts.reset("")
    halts.reset("ops-user")
    assert halts.active() is None

def test_invalid_config_fails_closed(tmp_path):
    with pytest.raises(ControlConfigError):
        cfg(tmp_path, max_cycle_loss_ratio=D("1.5"))
    with pytest.raises(ControlConfigError):
        cfg(tmp_path, max_daily_loss=D("0"))
    with pytest.raises(ControlConfigError):
        cfg(tmp_path, max_consecutive_failures=0)
    with pytest.raises(ControlConfigError):
        cfg(tmp_path, kill_switch_path="")

def test_audit_log_is_append_only_jsonl(tmp_path, halts):
    log = AuditLog(tmp_path / "audit.jsonl")
    d = decide("c1", config=cfg(tmp_path), halts=halts, **ok_inputs())
    log.write("c1", d, {"net_profit": D("2")})
    log.write("c2", d, {"net_profit": D("3")})
    lines = (tmp_path / "audit.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    import json
    first = json.loads(lines[0])
    assert first["cycle_id"] == "c1" and first["rule"] == "ALLOWED" and "ts" in first
