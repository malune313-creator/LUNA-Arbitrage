"""Logs that grow on every snapshot are capped by size; one previous file is kept. Paper only."""
from __future__ import annotations

from decimal import Decimal as D

from luna.risk_controls import AuditLog, ControlDecision


def test_audit_log_rotates_when_over_its_size_cap(tmp_path):
    path = tmp_path / "audit.jsonl"
    log = AuditLog(path, max_bytes=500)
    decision = ControlDecision(False, "KILL_SWITCH", "kill switch file present")
    for i in range(60):
        log.write(f"R-{i}", decision, {"net_profit": D("1")})
    assert path.exists() and path.stat().st_size <= 1000
    assert (tmp_path / "audit.jsonl.1").exists()
    assert path.read_text(encoding="utf-8").strip() != ""


def test_audit_log_without_cap_keeps_everything(tmp_path):
    path = tmp_path / "audit.jsonl"
    log = AuditLog(path)
    decision = ControlDecision(True, "ALLOWED", "all controls passed")
    for i in range(20):
        log.write(f"R-{i}", decision, {})
    assert len(path.read_text(encoding="utf-8").splitlines()) == 20
    assert not (tmp_path / "audit.jsonl.1").exists()
