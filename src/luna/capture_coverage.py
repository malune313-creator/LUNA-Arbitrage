"""Measure per-market order-book coverage in public recorder JSONL files."""
from __future__ import annotations

import argparse
import hashlib
import json
from itertools import chain
from pathlib import Path
from typing import Sequence

from luna.mvp.ws_feed import PREFIX, parse_publication
from luna.orderbook import books_from_all_payload

CONNECTION_EVENTS = frozenset({
    "connected", "connect_failed", "disconnected", "server_close",
    "reconnect_budget_exhausted", "stopped_by_duration",
})
PUBLICATION_EVENTS = frozenset({"publication", "unparsed"})


def _read_record(raw: bytes, recording_format: str) -> dict:
    row = json.loads(raw)
    if not isinstance(row, dict) or type(row.get("received_ms")) is not int:
        raise ValueError
    if recording_format == "rest":
        payload = row.get("payload")
        if not isinstance(payload, dict) or payload.get("status") != "ok":
            raise ValueError
    elif (
        not isinstance(row.get("event"), str)
        or not isinstance(row.get("session_id"), str)
        or not row["session_id"]
        or type(row.get("seq")) is not int
        or row["seq"] < 1
        or (row["event"] in PUBLICATION_EVENTS and not isinstance(row.get("raw"), str))
    ):
        raise ValueError
    return row


def _websocket_books(raw: str, symbols: set[str], received_ms: int) -> tuple[dict[str, bool], set[str]]:
    latest = {}
    valid = set()
    for part in raw.split("\n"):
        publication = parse_publication(part)
        if publication is None:
            continue
        channel, data = publication
        if not isinstance(channel, str) or not channel.startswith(PREFIX):
            continue
        symbol = channel[len(PREFIX):]
        if symbol in symbols:
            latest[symbol] = bool(books_from_all_payload({symbol: data}, received_ms))
            if latest[symbol]:
                valid.add(symbol)
    return latest, valid


type SessionFrames = dict[int, tuple[int, dict[str, bool] | None]]


def _joint_ws_windows(
    sessions: dict[str, SessionFrames], *, symbol_count: int,
    start_ms: int, window_ms: int, max_age_ms: int,
) -> set[int]:
    windows = set()
    for frames in sessions.values():
        latest: dict[str, int] = {}
        previous_seq = 0
        previous_ms = start_ms
        for seq, (received_ms, updates) in sorted(frames.items()):
            if seq != previous_seq + 1 or received_ms < previous_ms or updates is None:
                latest.clear()
            previous_seq, previous_ms = seq, received_ms
            if not updates:
                continue
            for symbol, valid in updates.items():
                if valid:
                    latest[symbol] = received_ms
                else:
                    latest.pop(symbol, None)
            if len(latest) == symbol_count and received_ms - min(latest.values()) <= max_age_ms:
                windows.add((received_ms - start_ms) // window_ms)
    return windows


def report_coverage(
    recordings: Sequence[Path],
    *,
    symbols: Sequence[str],
    start_ms: int,
    end_ms: int,
    window_ms: int,
    recording_format: str = "rest",
    joint_max_age_ms: int | None = None,
) -> dict:
    """Count windows with at least one valid book per symbol in [start_ms, end_ms)."""
    if start_ms >= end_ms or window_ms <= 0:
        raise ValueError("coverage requires start_ms < end_ms and a positive window_ms")
    if not recordings or not symbols:
        raise ValueError("coverage requires at least one recording and one market symbol")
    if recording_format not in ("rest", "websocket"):
        raise ValueError("recording_format must be rest or websocket")
    if joint_max_age_ms is not None and joint_max_age_ms < 0:
        raise ValueError("joint_max_age_ms must be non-negative")
    planned_windows = (end_ms - start_ms + window_ms - 1) // window_ms
    requested = set(symbols)
    valid_windows: dict[str, set[int]] = {symbol: set() for symbol in sorted(requested)}
    recorded_windows: set[int] = set()
    first_connections: dict[str, int] = {}
    connection_events: dict[tuple[str, int], dict] = {}
    joint_windows: set[int] = set()
    joint_sessions: dict[str, SessionFrames] = {}
    files = []
    records_in_span = 0
    first_received_ms = last_received_ms = None

    for path in recordings:
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for line_number, raw in enumerate(stream, start=1):
                digest.update(raw)
                if not raw.strip():
                    continue
                try:
                    row = _read_record(raw, recording_format)
                except ValueError:
                    expected = "a successful REST snapshot" if recording_format == "rest" else "a WebSocket recorder row"
                    raise ValueError(f"{path}:{line_number}: expected {expected}") from None
                received_ms = row["received_ms"]
                if recording_format == "websocket" and row["event"] == "connected":
                    session = row["session_id"]
                    seq = row["seq"]
                    first_connections[session] = min(seq, first_connections.get(session, seq))
                if not start_ms <= received_ms < end_ms:
                    continue
                window = (received_ms - start_ms) // window_ms
                records_in_span += 1
                first_received_ms = received_ms if first_received_ms is None else min(first_received_ms, received_ms)
                last_received_ms = received_ms if last_received_ms is None else max(last_received_ms, received_ms)
                if recording_format == "rest":
                    payload = row["payload"]
                    selected = {symbol: payload[symbol] for symbol in requested & payload.keys()}
                    has_sample = True
                    valid = books_from_all_payload(selected, received_ms)
                    if joint_max_age_ms is not None and len(valid) == len(requested):
                        joint_windows.add(window)
                else:
                    event = row["event"]
                    if event in CONNECTION_EVENTS:
                        connection_events[row["session_id"], row["seq"]] = {
                            key: row[key] for key in ("session_id", "seq", "received_ms", "event")
                        }
                    updates, valid = {}, set()
                    if event in PUBLICATION_EVENTS:
                        updates, valid = _websocket_books(row["raw"], requested, received_ms)
                    has_sample = bool(updates)
                    if joint_max_age_ms is not None:
                        frames = joint_sessions.setdefault(row["session_id"], {})
                        frame = (received_ms, None if event in CONNECTION_EVENTS else updates)
                        if frames.setdefault(row["seq"], frame) != frame:
                            raise ValueError(f"{path}:{line_number}: conflicting WebSocket frames for one sequence")
                if has_sample:
                    recorded_windows.add(window)
                for symbol in valid:
                    valid_windows[symbol].add(window)
        files.append({"file": str(path), "sha256": digest.hexdigest()})

    gaps = []
    previous_window = -1
    for window in chain(sorted(recorded_windows), (planned_windows,)):
        if window > previous_window + 1:
            gaps.append({
                "start_ms": start_ms + (previous_window + 1) * window_ms,
                "end_ms": min(end_ms, start_ms + window * window_ms),
                "windows": window - previous_window - 1,
            })
        previous_window = window

    result = {
        "files": files,
        "start_ms": start_ms,
        "end_ms": end_ms,
        "window_ms": window_ms,
        "planned_windows": planned_windows,
        "records_in_span": records_in_span,
        "first_received_ms": first_received_ms,
        "last_received_ms": last_received_ms,
        "windows_with_snapshot": len(recorded_windows),
        "snapshot_gaps": gaps,
        "markets": {
            symbol: {
                "valid_windows": len(windows),
                "missing_windows": planned_windows - len(windows),
            }
            for symbol, windows in valid_windows.items()
        },
    }
    if recording_format == "websocket":
        events = sorted(connection_events.values(), key=lambda row: (row["received_ms"], row["session_id"], row["seq"]))
        result["connection_events"] = events
        result["reconnects"] = sum(
            row["event"] == "connected" and row["seq"] > first_connections[row["session_id"]]
            for row in events
        )
    if joint_max_age_ms is not None:
        if recording_format == "websocket":
            joint_windows = _joint_ws_windows(
                joint_sessions, symbol_count=len(requested), start_ms=start_ms,
                window_ms=window_ms, max_age_ms=joint_max_age_ms,
            )
        result["joint_coverage"] = {
            "max_age_ms": joint_max_age_ms,
            "valid_windows": len(joint_windows),
            "missing_windows": planned_windows - len(joint_windows),
        }
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recordings", type=Path, nargs="+")
    parser.add_argument("--format", choices=("rest", "websocket"), default="rest", help="format of the recorder files")
    parser.add_argument("--symbols", nargs="+", required=True, help="market symbols to measure")
    parser.add_argument("--start-ms", type=int, required=True, help="planned start, inclusive (Unix ms)")
    parser.add_argument("--end-ms", type=int, required=True, help="planned end, exclusive (Unix ms)")
    parser.add_argument("--window-ms", type=int, required=True, help="planned window length in milliseconds")
    parser.add_argument("--joint-max-age-ms", type=int, help="count joint windows with this book age limit")
    args = parser.parse_args(argv)
    try:
        result = report_coverage(
            args.recordings, symbols=args.symbols, start_ms=args.start_ms,
            end_ms=args.end_ms, window_ms=args.window_ms, recording_format=args.format,
            joint_max_age_ms=args.joint_max_age_ms,
        )
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
