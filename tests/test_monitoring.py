import json
from decimal import Decimal as D

from luna.controls import RunControls
from luna.cycle_state import CycleState, PaperCycleStore
from luna.monitoring import build_snapshot
from luna.paper_runner import Decision, PaperReport, OriginSummary
from luna.risk_controls import AuditLog, ControlConfig, HaltStore

def report():
    return PaperReport(
        decisions=(Decision("r1", "IRR", True, "ACCEPTED"), Decision("r2", "USDT", False, "ILLIQUID")),
        by_origin=(OriginSummary("IRR", 1, 1, D("5"), None, None),),
        reject_reasons={"ILLIQUID": 1},
        residuals={"BTC": D("0.001")},
    )

def test_snapshot_reports_counts_states_halt_and_audit(tmp_path):
    store = PaperCycleStore(tmp_path / "c.db")
    store.create("c1", "o", "r1")
    store.transition("c1", "e1", CycleState.RESERVED, expected_version=0)
    halts = HaltStore(tmp_path / "h.db")
    halts.halt("manual test")
    audit = AuditLog(tmp_path / "a.jsonl")
    from luna.risk_controls import ControlDecision
    audit.write("r1", ControlDecision(False, "HALTED", "x"), {"net_profit": D("5")})
    snap = build_snapshot(report(), cycle_store=store, cycle_ids=["c1"], halts=halts, audit_path=tmp_path / "a.jsonl")
    assert snap["decisions"] == {"total": 2, "accepted": 1, "rejected": 1}
    assert snap["net_profit_total"] == "5"
    assert snap["residuals"] == {"BTC": "0.001"}
    assert snap["cycle_states"] == {"RESERVED": 1}
    assert snap["halt"] == "manual test"
    assert snap["audit_rules"] == {"HALTED": 1}
    json.dumps(snap)  # JSON-serializable, Decimals as strings

def test_snapshot_without_optional_sources():
    snap = build_snapshot(report())
    assert "cycle_states" not in snap and "halt" not in snap and "audit_rules" not in snap
