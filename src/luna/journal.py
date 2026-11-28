"""Decision journal for a recorded run. Offline, paper only, no network, no credentials.

Turns a public JSONL recording into three files a person can read a week later:

* `run.json`: what was run. Recording SHA-256, snapshot count and time range, every parameter, and the
  limitations in force (fee UNVERIFIED, constraints PLACEHOLDER). Nothing here is a profit claim.
* `journal.jsonl`: one record per evaluated route or gate note, with UTC time, snapshot index, route id,
  amount, screen profit, replay verdict and reason. Each record carries the schema and the run id.
* `summary.json`: counts by verdict and reason, and the best screen profit seen.

Plus `README.md`, which explains every field in plain words.

Changes no rule and no market. It reuses `luna.replay.replay` and does not touch the live service.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal as D
from pathlib import Path

from luna.replay import load_snapshots, replay

SCHEMA = "luna.journal.v1"
LIMITATIONS = {
    "fee": "UNVERIFIED per-leg fee (operator input). Base tier 0.25% IRT / 0.13% USDT is documented, not applied here.",
    "constraints": "PLACEHOLDER: replay uses internal placeholder constraints, not verified Nobitex rules.",
    "profit": "Replay measures the recording. It is not a profit claim and not a forecast.",
}


def _utc(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat(timespec="milliseconds")


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run_journal(recording: Path, out_dir: Path, *, stride: int = 15, fee: D = D("0.001"), top_n: int = 20,
                required_latency_ms: int = 5_000, max_age_ms: int = 15_000,
                max_unwind_loss_ratio: D = D("0.05")) -> dict:
    if stride <= 0:
        raise ValueError("stride must be positive")
    recording = Path(recording)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    snaps = load_snapshots(recording)
    if not snaps:
        raise ValueError("recording has no snapshots")
    indices = list(range(0, len(snaps), stride))
    grid = (0, required_latency_ms, 2 * required_latency_ms)
    results = replay(snaps, indices=indices, fee=fee, top_n=top_n, required_latency_ms=required_latency_ms,
                     latency_grid_ms=grid, max_age_ms=max_age_ms, max_unwind_loss_ratio=max_unwind_loss_ratio)
    run_id = _sha256(recording)[:12] + "-" + str(snaps[0].received_ms)
    run = {
        "schema": SCHEMA,
        "run_id": run_id,
        "recording_file": recording.name,
        "recording_sha256": _sha256(recording),
        "snapshots": len(snaps),
        "first_received_utc": _utc(snaps[0].received_ms),
        "last_received_utc": _utc(snaps[-1].received_ms),
        "evaluated_indices": len(indices),
        "parameters": {"stride": stride, "fee": str(fee), "top_n": top_n,
                       "required_latency_ms": required_latency_ms, "max_age_ms": max_age_ms,
                       "max_unwind_loss_ratio": str(max_unwind_loss_ratio)},
        "limitations": LIMITATIONS,
    }
    records = []
    for r in results:
        idx = r.get("index")
        ms = r.get("received_ms")
        if ms is None and isinstance(idx, int) and 0 <= idx < len(snaps):
            ms = snaps[idx].received_ms  # replay rows carry only the snapshot index
        rec = {"schema": SCHEMA, "run_id": run_id,
               "kind": "ROUTE" if "route_id" in r else "GATE_NOTE",
               "snapshot_index": r.get("index"),
               "received_ms": ms, "received_utc": _utc(ms) if isinstance(ms, int) else None}
        rec.update({k: v for k, v in r.items() if k not in ("index", "received_ms")})
        records.append(rec)
    reasons = Counter(r.get("reason") or r.get("note") or "UNKNOWN" for r in records)
    accepted = sum(1 for r in records if r.get("accepted") is True)
    screens = [D(r["screen_net_profit"]) for r in records if r.get("screen_net_profit") is not None]
    summary = {
        "schema": SCHEMA, "run_id": run_id,
        "records": len(records),
        "routes": sum(1 for r in records if r["kind"] == "ROUTE"),
        "accepted_at_required_latency": accepted,
        "reasons": dict(reasons),
        "best_screen_net_profit": str(max(screens)) if screens else None,
        "note": LIMITATIONS["profit"],
    }
    _write(out_dir / "run.json", json.dumps(run, ensure_ascii=False, indent=2, sort_keys=True))
    _write(out_dir / "journal.jsonl", "".join(json.dumps(r, ensure_ascii=False, default=str) + "\n" for r in records))
    _write(out_dir / "summary.json", json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    _write(out_dir / "README.md", _readme())
    return {"run": run, "summary": summary, "out_dir": str(out_dir)}


def _write(path: Path, text: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def _readme() -> str:
    return """# Journal files

- run.json: the run. recording_sha256 identifies the exact input. limitations lists what this run did not verify.
- journal.jsonl: one line per evaluated route (kind=ROUTE) or gate note (kind=GATE_NOTE).
  - received_utc / received_ms: when the snapshot was received, UTC and milliseconds.
  - snapshot_index: position in the recording.
  - route_id, amount: the route and the size tested.
  - screen_net_profit: profit before the execution check, using the placeholder constraints.
  - reason: the replay verdict (ACCEPTED or the reason it was refused).
  - accepted: true only when the replay accepted the route at the required latency.
- summary.json: counts by reason, and the best screen profit. Not a profit claim.

Every number here comes from the recording and the parameters in run.json. Change a parameter, rerun, and compare run ids.
"""
