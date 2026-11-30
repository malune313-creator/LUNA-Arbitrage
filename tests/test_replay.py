"""Replay harness on a small synthetic recording (checks the pipeline and labels, not profitability)."""
import json
import unittest
from decimal import Decimal as D

from luna.replay import build_history, load_snapshots, replay


def _payload(scale: float) -> dict:
    def side(bid, ask):
        return {"bids": [[str(bid), "100"]], "asks": [[str(ask), "100"]], "lastUpdate": 1}
    return {
        "status": "ok",
        "USDTIRT": side(100.5 * scale, 100.6 * scale),
        "MAGICIRT": side(0.9 * scale, 1.0 * scale),
        "MAGICUSDT": side(1.0 * scale, 1.01 * scale),
    }


def _write(path, n=3, step_ms=5_000):
    with path.open("w", encoding="utf-8") as fh:
        for i in range(n):
            fh.write(json.dumps({"source": "t", "received_ms": 10_000 + i * step_ms,
                                 "payload": _payload(1.0 + 0.001 * i)}) + "\n")


def test_loader_preserves_exchange_time_separately_from_receive_time(tmp_path):
    path = tmp_path / "rec.jsonl"
    _write(path)
    snaps = load_snapshots(path)
    assert [s.received_ms for s in snaps] == [10_000, 15_000, 20_000]
    assert all(b.exchange_timestamp_ms == 1 for s in snaps for b in s.books.values())
    assert all(b.received_timestamp_ms == s.received_ms for s in snaps for b in s.books.values())
    hist = build_history(snaps)
    assert len(hist["USDTIRT"]) == 3


def test_replay_runs_and_labels_evidence_as_recorded(tmp_path):
    path = tmp_path / "rec.jsonl"
    _write(path)
    out = replay(load_snapshots(path), indices=[2], fee=D("0.001"), top_n=5,
                 required_latency_ms=5_000, latency_grid_ms=(0, 5_000, 10_000),
                 max_age_ms=15_000, max_unwind_loss_ratio=D("0.05"))
    assert out, "replay must return at least one entry (route or gate note)"
    for entry in out:
        if "route_id" in entry:
            assert entry["evidence"] == "REPLAYED"
            assert entry["reason"] in {
                "ACCEPTED", "INFEASIBLE_AT_REQUIRED_LATENCY", "UNPROFITABLE_AT_LATENCY",
                "UNWIND_UNAVAILABLE", "UNWIND_RISK_EXCEEDED", "SLIPPAGE_EXCEEDED", "SLIPPAGE_UNMEASURABLE",
            }
        else:
            assert "note" in entry

def test_loader_rejects_reversed_recording(tmp_path):
    path = tmp_path / "reversed.jsonl"
    _write(path, step_ms=-1)
    with unittest.TestCase().assertRaisesRegex(ValueError, "line 2.*precedes"):
        load_snapshots(path)


def test_loader_rejects_fractional_and_boolean_timestamps(tmp_path):
    path = tmp_path / "bad.jsonl"
    for value in (1.5, True, -1):
        path.write_text(json.dumps({"received_ms": value, "payload": _payload(1)}), encoding="utf-8")
        with unittest.TestCase().assertRaisesRegex(ValueError, "line 1.*non-negative integer"):
            load_snapshots(path)


def test_replay_rejects_missing_frame_and_reversed_snapshots(tmp_path):
    path = tmp_path / "recording.jsonl"
    _write(path)
    snapshots = load_snapshots(path)
    options = dict(fee=D("0.001"), top_n=5, required_latency_ms=5_000,
                   latency_grid_ms=(0, 5_000), max_age_ms=15_000,
                   max_unwind_loss_ratio=D("0.05"))
    for index in (-1, 3, True):
        with unittest.TestCase().assertRaisesRegex(ValueError, "replay index"):
            replay(snapshots, indices=[index], **options)
    with unittest.TestCase().assertRaisesRegex(ValueError, "ordered"):
        replay(snapshots[::-1], indices=[0], **options)
