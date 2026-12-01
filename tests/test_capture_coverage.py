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


def test_joint_rest_coverage_requires_one_complete_snapshot(tmp_path):
    path = tmp_path / "rest.jsonl"
    book = {"bids": [["10", "1"]], "asks": [["11", "1"]]}
    path.write_text("".join(
        json.dumps({"received_ms": timestamp, "payload": {"status": "ok", **dict.fromkeys(symbols, book)}}) + "\n"
        for timestamp, symbols in (
            (1000, ("BTCIRT",)), (1100, ("ETHIRT",)), (2000, ("BTCIRT", "ETHIRT")),
        )
    ), encoding="utf-8")
    result = report_coverage(
        [path], symbols=["BTCIRT", "ETHIRT"], start_ms=1000, end_ms=3000, window_ms=1000,
        joint_max_age_ms=5000,
    )
    assert all(market["valid_windows"] == 2 for market in result["markets"].values())
    assert result["joint_coverage"] == {"max_age_ms": 5000, "valid_windows": 1, "missing_windows": 1}


def test_raw_ws_recording_is_rejected_with_file_and_line(tmp_path, capsys):
    raw = tmp_path / "ws.jsonl"
    raw.write_text('\n{"received_ms":2000,"event":"connected"}\n', encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        main([str(raw), "--symbols", "BTCIRT", "--start-ms", "1000", "--end-ms", "3000",
              "--window-ms", "1000"])
    assert exc.value.code == 2
    assert f"{raw}:2: expected a successful REST snapshot" in capsys.readouterr().err


def test_websocket_coverage_counts_batched_books_and_reconnects(tmp_path, capsys):
    def push(channel, bids, asks):
        return json.dumps({"push": {"channel": channel, "pub": {"data": {"bids": bids, "asks": asks}}}})

    levels = [["10", "1"]], [["11", "1"]]
    btc = push("public:orderbook-BTCIRT", *levels)
    eth = push("public:orderbook-ETHIRT", *levels)
    invalid = push("public:orderbook-ETHIRT", [], levels[1])
    trades = push("public:trades-BTCIRT", *levels)
    first = tmp_path / "session_000.jsonl"
    second = tmp_path / "session_001.jsonl"
    for path, frames in (
        (first, [(1, 900, "connected", ""), (2, 1_100, "publication", f"{{}}\n{btc}\n{eth}"),
                 (3, 1_500, "disconnected", ""), (4, 2_100, "connect_failed", "")]),
        (second, [(5, 2_500, "connected", ""), (6, 2_600, "publication", trades),
                  (7, 3_100, "unparsed", f"{btc}\n{invalid}"), (8, 4_100, "ping_or_empty", "{}"),
                  (9, 5_000, "publication", eth)]),
    ):
        path.write_text("".join(
            json.dumps({"session_id": "session", "seq": seq, "received_ms": timestamp,
                        "event": event, "raw": raw}) + "\n"
            for seq, timestamp, event, raw in frames
        ), encoding="utf-8")

    assert main([
        str(second), str(first), "--format", "websocket", "--symbols", "BTCIRT", "ETHIRT",
        "--start-ms", "1000", "--end-ms", "5000", "--window-ms", "1000",
    ]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["planned_windows"] == 4
    assert result["records_in_span"] == 7
    assert result["windows_with_snapshot"] == 2
    assert result["snapshot_gaps"] == [
        {"start_ms": 2000, "end_ms": 3000, "windows": 1},
        {"start_ms": 4000, "end_ms": 5000, "windows": 1},
    ]
    assert result["markets"] == {
        "BTCIRT": {"valid_windows": 2, "missing_windows": 2},
        "ETHIRT": {"valid_windows": 1, "missing_windows": 3},
    }
    assert result["reconnects"] == 1
    assert [(row["seq"], row["event"]) for row in result["connection_events"]] == [
        (3, "disconnected"), (4, "connect_failed"), (5, "connected"),
    ]


def test_joint_websocket_coverage_uses_fresh_books_from_one_contiguous_session(tmp_path):
    def book(symbol, valid=True):
        return json.dumps({"push": {"channel": f"public:orderbook-{symbol}", "pub": {"data": {
            "bids": [["10", "1"]], "asks": [["11", "1"]] if valid else [],
        }}}})

    btc, eth = book("BTCIRT"), book("ETHIRT")
    earlier = tmp_path / "session_000.jsonl"
    later = tmp_path / "session_001.jsonl"
    for path, frames in (
        (earlier, [("one", 1, 1000, "publication", btc), ("one", 2, 5999, "publication", eth),
                   ("one", 3, 6000, "publication", eth), ("one", 4, 6001, "publication", eth)]),
        (later, [("one", 5, 6100, "publication", btc + "\n" + book("BTCIRT", False)),
                 ("one", 6, 6200, "publication", eth), ("one", 7, 6300, "publication", btc),
                 ("one", 8, 6400, "disconnected", ""), ("one", 9, 6450, "connected", ""),
                 ("one", 10, 6500, "publication", eth), ("one", 12, 6600, "publication", btc),
                 ("one", 13, 6700, "publication", eth),
                 ("two", 1, 6800, "publication", eth)]),
    ):
        path.write_text("".join(
            json.dumps({"session_id": session, "seq": seq, "received_ms": timestamp,
                        "event": event, "raw": raw}) + "\n"
            for session, seq, timestamp, event, raw in frames
        ), encoding="utf-8")

    params = dict(symbols=["BTCIRT", "ETHIRT"], start_ms=1000, end_ms=7000, window_ms=1,
                  recording_format="websocket")
    inclusive = report_coverage([later, earlier], **params, joint_max_age_ms=5000)
    strict = report_coverage([later, earlier], **params, joint_max_age_ms=4999)
    assert inclusive["joint_coverage"] == {"max_age_ms": 5000, "valid_windows": 4, "missing_windows": 5996}
    assert strict["joint_coverage"]["valid_windows"] == 3
