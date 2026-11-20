"""Read-only monitoring snapshot for a paper session. No side effects beyond reads."""
from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path
from typing import Any

from luna.controls import read_audit
from luna.cycle_state import PaperCycleStore
from luna.paper_runner import PaperReport
from luna.risk_controls import HaltStore


def build_snapshot(
    report: PaperReport,
    *,
    cycle_store: PaperCycleStore | None = None,
    cycle_ids: Sequence[str] = (),
    halts: HaltStore | None = None,
    audit_path: str | Path | None = None,
) -> dict[str, Any]:
    accepted = [d for d in report.decisions if d.accepted]
    snapshot: dict[str, Any] = {
        "decisions": {
            "total": len(report.decisions),
            "accepted": len(accepted),
            "rejected": len(report.decisions) - len(accepted),
        },
        "reject_reasons": dict(sorted(report.reject_reasons.items())),
        "net_profit_by_origin": {s.origin: str(s.net_profit) for s in report.by_origin},
        "residuals": {k: str(v) for k, v in report.residuals.items()},
        "net_profit_total": str(sum((s.net_profit for s in report.by_origin), Decimal("0"))),
    }
    if cycle_store is not None:
        snapshot["cycle_states"] = dict(sorted(Counter(cycle_store.get(c).state.value for c in cycle_ids).items()))
    if halts is not None:
        snapshot["halt"] = halts.active()
    if audit_path is not None:
        rules = Counter(r["rule"] for r in read_audit(audit_path))
        snapshot["audit_rules"] = dict(sorted(rules.items()))
    return snapshot
