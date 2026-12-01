import hashlib
import json
import sys
from pathlib import Path
from runpy import run_path

import pytest

from luna.mvp.config import MvpConfig
from luna.mvp.service import LunaService
from luna.mvp.ws_feed import PREFIX

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "replay_reference_archive.py"
VALID = {"asks": [["3", "1"]], "bids": [["2", "1"]]}
CROSSED = {"asks": [["2", "1"]], "bids": [["3", "1"]]}


def publication(timestamp, symbol, payload=VALID):
    return timestamp, "publication", json.dumps({
        "push": {"channel": PREFIX + symbol, "pub": {"data": payload}},
    })


def write_stream(capture, session, events):
    path = capture / f"{session}_000.jsonl"
    with path.open("w", encoding="utf-8") as stream:
        for sequence, (timestamp, event, raw) in enumerate(events):
            record = {
                "received_ms": timestamp, "session_id": session,
                "seq": sequence, "event": event, "raw": raw,
            }
            stream.write(json.dumps(record) + "\n")
    return path


def test_replay_retires_invalid_and_disconnected_books(tmp_path, monkeypatch, capsys):
    books = write_stream(tmp_path, "books", [
        publication(1000, "BTCIRT"),
        publication(1000, "BTCUSDT"),
        publication(1050, "BTCIRT"),
        publication(1200, "BTCIRT"),
        publication(1500, "BTCIRT"),
        publication(1700, "BTCUSDT"),
        publication(7000, "BTCIRT"),
    ])
    reference = write_stream(tmp_path, "reference", [
        publication(1000, "USDTIRT"),
        publication(1100, "USDTIRT", CROSSED),
        publication(1300, "USDTIRT"),
        (1400, "disconnected", ""),
        (1600, "connected", ""),
    ])
    manifest = {
        "collector_commit": "synthetic",
        "sha256": {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                   for path in (books, reference)},
        "valid_books": {"BTCIRT": 5, "BTCUSDT": 2, "USDTIRT": 2},
    }
    (tmp_path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    report = tmp_path / "report.json"
    records_path = tmp_path / "output" / "records.jsonl"
    records_path.parent.mkdir()
    monkeypatch.setattr(sys, "argv", [
        str(SCRIPT), str(tmp_path), "--output", str(report), "--records-output", str(records_path),
    ])
    run_path(str(SCRIPT), run_name="__main__")
    result = json.loads(report.read_text(encoding="utf-8"))
    assert result["complete_by_receive_age_ms"] == dict.fromkeys(("2000", "3000", "5000", "8000"), 3)
    assert result["session_disconnect_or_close_events"] == 1
    assert result["blocking_books_at_5000_ms"] == {
        "BTCIRT": {"missing": 0, "stale": 0},
        "BTCUSDT": {"missing": 0, "stale": 1},
        "USDTIRT": {"missing": 6, "stale": 0},
    }

    records = {record["received_ms"]: record for record in map(json.loads, records_path.read_text().splitlines())}
    assert len(records) == result["reference_event_timestamps"]
    assert records[1300]["book_received_ms"] == {"BTCIRT": 1200, "BTCUSDT": 1000, "USDTIRT": 1300}
    assert "USDTIRT" not in records[1100]["payload"]
    assert "USDTIRT" not in records[1400]["payload"]
    assert records[7000]["book_received_ms"]["BTCUSDT"] == 1700

    service = LunaService(MvpConfig(state_dir=tmp_path / "paper"))
    try:
        assert len(list(service.replay(records.values()))) == len(records)
        snapshots = {}
        for line in capsys.readouterr().out.splitlines():
            if line.startswith("snapshot "):
                snapshot = json.loads(line.removeprefix("snapshot "))
                snapshots[snapshot["received_ms"]] = snapshot
        assert snapshots[1050]["ref_usdtirt"]["age_ms"] == 50
        assert snapshots[1100]["ref_usdtirt"] is None
        assert snapshots[1300]["ref_usdtirt"]["age_ms"] == 0
        assert snapshots[1400]["ref_usdtirt"] is None
        assert service.ledger.trades == []
    finally:
        service.close()

    records_path.unlink()
    report.unlink()
    with reference.open("a", encoding="utf-8") as stream:
        stream.write("\n")
    with pytest.raises(AssertionError, match=reference.name):
        run_path(str(SCRIPT), run_name="__main__")
    assert not report.exists()
    assert not records_path.exists()
