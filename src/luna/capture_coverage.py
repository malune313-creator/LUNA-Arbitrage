"""Measure per-market coverage in public REST recorder JSONL files."""
from __future__ import annotations

import argparse
import hashlib
import json
from itertools import chain
from pathlib import Path
from typing import Sequence

from luna.orderbook import books_from_all_payload


def report_coverage(
    recordings: Sequence[Path],
    *,
    symbols: Sequence[str],
    start_ms: int,
    end_ms: int,
    window_ms: int,
) -> dict:
    """Count windows with at least one valid book per symbol in [start_ms, end_ms)."""
    if start_ms >= end_ms or window_ms <= 0:
        raise ValueError("coverage requires start_ms < end_ms and a positive window_ms")
    if not recordings or not symbols:
        raise ValueError("coverage requires at least one recording and one market symbol")
    planned_windows = (end_ms - start_ms + window_ms - 1) // window_ms
    valid_windows: dict[str, set[int]] = {symbol: set() for symbol in sorted(set(symbols))}
    recorded_windows: set[int] = set()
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
                    row = json.loads(raw)
                    received_ms = row["received_ms"]
                    payload = row["payload"]
                    if (type(received_ms) is not int or not isinstance(payload, dict)
                            or payload.get("status") != "ok"):
                        raise ValueError
                except (KeyError, TypeError, ValueError):
                    raise ValueError(f"{path}:{line_number}: expected a successful REST snapshot") from None
                if not start_ms <= received_ms < end_ms:
                    continue
                window = (received_ms - start_ms) // window_ms
                recorded_windows.add(window)
                records_in_span += 1
                first_received_ms = received_ms if first_received_ms is None else min(first_received_ms, received_ms)
                last_received_ms = received_ms if last_received_ms is None else max(last_received_ms, received_ms)
                selected = {symbol: payload[symbol] for symbol in valid_windows.keys() & payload.keys()}
                for symbol in books_from_all_payload(selected, received_ms):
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

    return {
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recordings", type=Path, nargs="+")
    parser.add_argument("--symbols", nargs="+", required=True, help="market symbols to measure")
    parser.add_argument("--start-ms", type=int, required=True, help="planned start, inclusive (Unix ms)")
    parser.add_argument("--end-ms", type=int, required=True, help="planned end, exclusive (Unix ms)")
    parser.add_argument("--window-ms", type=int, required=True, help="planned window length in milliseconds")
    args = parser.parse_args(argv)
    try:
        result = report_coverage(
            args.recordings, symbols=args.symbols, start_ms=args.start_ms,
            end_ms=args.end_ms, window_ms=args.window_ms,
        )
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
