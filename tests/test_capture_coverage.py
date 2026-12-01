import hashlib
import json

import pytest

from luna.capture_coverage import main, report_coverage


def test_coverage_counts_planned_windows_across_rotated_files(tmp_path, capsys):
    valid = {"bids": [["10", "1"]], "asks": [["11", "1"]]}
    crossed = {"bids": [["12", "1"]], "asks": [["11", "1"]]}
    first = tmp_path / "first.jsonl"
    second = tmp_path / "second.jsonl"
    for path, snapshots in (
        (first, [(999, {"BTCIRT": valid}), (2_000, {"BTCIRT": valid}),
                 (2_400, {"BTCIRT": valid, "ETHIRT": valid})]),
        (second, [(4_500, {"BTCIRT": valid, "ETHIRT": crossed}), (5_100, {}),
                  (6_500, {"BTCIRT": valid, "ETHIRT": valid})]),
    ):
        path.write_text("".join(
            json.dumps({"received_ms": timestamp, "payload": {"status": "ok", **books}}) + "\n"
            for timestamp, books in snapshots
        ), encoding="utf-8")

    assert main([
        str(second), str(first), "--symbols", "BTCIRT", "ETHIRT", "USDTIRT",
        "--start-ms", "1000", "--end-ms", "6500", "--window-ms", "1000",
    ]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["planned_windows"] == 6
    assert result["records_in_span"] == 4
    assert result["windows_with_snapshot"] == 3
    assert (result["first_received_ms"], result["last_received_ms"]) == (2_000, 5_100)
    assert result["snapshot_gaps"] == [
        {"start_ms": 1_000, "end_ms": 2_000, "windows": 1},
        {"start_ms": 3_000, "end_ms": 4_000, "windows": 1},
        {"start_ms": 6_000, "end_ms": 6_500, "windows": 1},
    ]
    assert result["markets"] == {
        "BTCIRT": {"valid_windows": 2, "missing_windows": 4},
        "ETHIRT": {"valid_windows": 1, "missing_windows": 5},
        "USDTIRT": {"valid_windows": 0, "missing_windows": 6},
    }
    assert result["files"] == [
        {"file": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        for path in (second, first)
    ]


def test_empty_recording_reports_entire_span_as_a_gap(tmp_path):
    empty = tmp_path / "empty.jsonl"
    empty.touch()
    result = report_coverage([empty], symbols=["BTCIRT"], start_ms=1000, end_ms=2500, window_ms=1000)
    assert result["first_received_ms"] is None
    assert result["last_received_ms"] is None
    assert result["snapshot_gaps"] == [{"start_ms": 1000, "end_ms": 2500, "windows": 2}]
    assert result["markets"]["BTCIRT"] == {"valid_windows": 0, "missing_windows": 2}


def test_raw_ws_recording_is_rejected_with_file_and_line(tmp_path, capsys):
    raw = tmp_path / "ws.jsonl"
    raw.write_text('\n{"received_ms":2000,"event":"connected"}\n', encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        main([str(raw), "--symbols", "BTCIRT", "--start-ms", "1000", "--end-ms", "3000",
              "--window-ms", "1000"])
    assert exc.value.code == 2
    assert f"{raw}:2: expected a successful REST snapshot" in capsys.readouterr().err
