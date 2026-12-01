"""Measure reference-order-book freshness from a retained Nobitex capture."""

import argparse
import hashlib
import heapq
import json
from collections import Counter
from itertools import groupby
from pathlib import Path

from luna.mvp.ws_feed import PREFIX, parse_publication
from luna.orderbook import books_from_all_payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path, help="directory containing the extracted capture")
    parser.add_argument("--output", type=Path, default=Path("archive-reference-coverage.json"))
    parser.add_argument("--records-output", type=Path, help="write reference snapshots as replay JSONL")
    args = parser.parse_args()
    if args.records_output and args.records_output.resolve() == args.output.resolve():
        parser.error("--records-output must differ from --output")
    capture = args.capture
    manifest = json.loads((capture / "manifest.json").read_text())
    symbols = {"BTCIRT", "BTCUSDT", "USDTIRT"}
    files = sorted(capture.glob("*.jsonl"))
    assert files, "archive contains no recorder streams"
    assert {path.name for path in files} == {
        name for name in manifest["sha256"] if name.endswith(".jsonl")
    }, "archive streams differ from manifest"

    def records(paths):
        previous = None
        for path in paths:
            with path.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            assert digest == manifest["sha256"][path.name], path.name
            with path.open() as stream:
                for line in stream:
                    record = json.loads(line)
                    key = (record["received_ms"], record["session_id"], record["seq"])
                    assert previous is None or previous < key, "recorder order regressed"
                    previous = key
                    yield key, record

    streams = [
        records(list(paths))
        for _, paths in groupby(files, key=lambda path: path.stem.rsplit("_", 1)[0])
    ]
    updates = Counter()
    complete = Counter()
    missing_at_5s = Counter()
    stale_at_5s = Counter()
    books = {}
    replay_records = []
    sessions_ended = 0
    reference_events = 0
    for now, events in groupby(heapq.merge(*streams, key=lambda item: item[0]), key=lambda item: item[0][0]):
        changed = False
        for (_, session, _), record in events:
            if record["event"] in {"connected", "disconnected", "server_close", "stopped_by_duration"}:
                sessions_ended += record["event"] in {"disconnected", "server_close"}
                retired = [symbol for symbol, (owner, _, _) in books.items() if owner == session]
                for symbol in retired:
                    del books[symbol]
                changed |= bool(retired)
                continue
            for part in record.get("raw", "").splitlines():
                publication = parse_publication(part)
                if not publication or not publication[0].startswith(PREFIX):
                    continue
                channel, payload = publication
                symbol = channel[len(PREFIX):]
                if symbol not in symbols:
                    continue
                if books_from_all_payload({symbol: payload}, now):
                    books[symbol] = (session, now, payload)
                    updates[symbol] += 1
                    changed = True
                elif symbol in books and books[symbol][0] == session:
                    del books[symbol]
                    changed = True
        if changed:
            reference_events += 1
            missing_at_5s.update(symbols - books.keys())
            stale_at_5s.update(symbol for symbol, (_, received, _) in books.items() if now - received > 5000)
            if symbols <= books.keys():
                oldest_age = max(now - books[symbol][1] for symbol in symbols)
                for window in (2000, 3000, 5000, 8000):
                    complete[window] += oldest_age <= window

            if args.records_output is not None:
                replay_records.append({
                    "received_ms": now,
                    "payload": {"status": "ok", **{symbol: books[symbol][2] for symbol in sorted(books)}},
                    "book_received_ms": {symbol: books[symbol][1] for symbol in sorted(books)},
                })

    assert all(updates[s] == manifest["valid_books"][s] for s in symbols), updates
    assert reference_events > 0
    report = {
        "source": "nexus-public-capture-1800s",
        "collector_commit": manifest["collector_commit"],
        "reference_event_timestamps": reference_events,
        "reference_updates": dict(updates),
        "session_disconnect_or_close_events": sessions_ended,
        "complete_by_receive_age_ms": {w: complete[w] for w in (2000, 3000, 5000, 8000)},
        "blocking_books_at_5000_ms": {
            symbol: {"missing": missing_at_5s[symbol], "stale": stale_at_5s[symbol]}
            for symbol in sorted(symbols)
        },
        "scope": "WebSocket book coverage only",
    }
    if args.records_output is not None:
        with args.records_output.open("w", encoding="utf-8") as stream:
            for record in replay_records:
                stream.write(json.dumps(record) + "\n")
    print(json.dumps(report, indent=2))
    args.output.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
