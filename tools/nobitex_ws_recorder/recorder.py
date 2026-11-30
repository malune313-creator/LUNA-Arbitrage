"""Raw public WebSocket recorder for Nobitex (Centrifugo protocol, no SDK, no credentials).

Writes one JSON object per received frame, never altering the raw text. Connection events are
recorded in the same file with their own event type. Only public channels are subscribed.

Usage:
  python recorder.py --channels public:orderbook-BTCIRT public:trades-BTCIRT --hours 6 --out-dir recordings/nobitex/websocket
"""
from __future__ import annotations

import argparse
import itertools
import json
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from luna.mvp.wsclient import WsConnection, WsError

WS_URL = "wss://ws.nobitex.ir/connection/websocket"
MAX_CHANNELS_PER_CONNECTION = 450  # documented
PUBLIC_PREFIX = "public:"


@dataclass
class RecorderConfig:
    channels: list[str]
    out_dir: Path
    url: str = WS_URL
    duration_s: float | None = None
    max_reconnects: int = 20
    backoff_s: float = 2.0
    backoff_cap_s: float = 60.0
    read_timeout_s: float = 60.0
    max_file_bytes: int = 200_000_000

    def __post_init__(self) -> None:
        if not self.channels:
            raise ValueError("at least one channel is required")
        if len(self.channels) > MAX_CHANNELS_PER_CONNECTION:
            raise ValueError("too many channels for one connection")
        for channel in self.channels:
            if not channel.startswith(PUBLIC_PREFIX):
                raise ValueError(f"only public channels are recorded: {channel}")


@dataclass
class SessionStats:
    frames: int = 0
    publication_frames: int = 0
    reconnects: int = 0
    errors: int = 0
    files: list[str] = field(default_factory=list)


class RawWriter:
    """Append-only JSONL with size-based rotation. Each line is complete before the next begins."""

    def __init__(self, out_dir: Path, session_id: str, max_bytes: int) -> None:
        self.out_dir = out_dir
        self.session_id = session_id
        self.max_bytes = max_bytes
        self.index = 0
        self.seq = itertools.count(1)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self._open_next()

    def _path(self) -> Path:
        return self.out_dir / f"{self.session_id}_{self.index:03d}.jsonl"

    def _open_next(self) -> None:
        self.path = self._path()
        self._fh = self.path.open("a", encoding="utf-8")
        self.stats_files_marker = str(self.path)

    def write(self, event: dict) -> None:
        if self.max_bytes and self._fh.tell() >= self.max_bytes:
            self._fh.flush()
            self._fh.close()
            self.index += 1
            self._open_next()
        record = {"session_id": self.session_id, "seq": next(self.seq), **event}
        self._fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        self._fh.flush()

    def close(self) -> None:
        self._fh.flush()
        self._fh.close()


def _is_push_part(part: str) -> bool:
    try:
        msg = json.loads(part)
    except json.JSONDecodeError:
        return False
    return isinstance(msg, dict) and "push" in msg


def _classify(text: str) -> tuple[str, bool]:
    """Return (event_type, parsed_ok). The raw text is always stored unchanged."""
    if text == "{}":
        return "ping_or_empty", True
    try:
        msg = json.loads(text)
    except json.JSONDecodeError:
        # Centrifugo may send several JSON objects in one frame, separated by newlines.
        # The raw text is stored unchanged; the frame counts as a publication when any part is a push.
        if any(_is_push_part(part) for part in text.split("\n")):
            return "publication", True
        return "unparsed", False
    if not isinstance(msg, dict):
        return "unparsed", False
    if "push" in msg:
        return "publication", True
    if "error" in msg:
        return "error", True
    if "connect" in msg:
        return "connect_reply", True
    if "subscribe" in msg:
        return "subscribe_reply", True
    return "other", True


def run(cfg: RecorderConfig, connect: Callable[[str], WsConnection] = WsConnection.connect,
        clock_ms: Callable[[], int] = lambda: int(time.time() * 1000),
        sleep: Callable[[float], None] = time.sleep) -> SessionStats:
    session_id = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + "_" + uuid.uuid4().hex[:6]
    writer = RawWriter(cfg.out_dir, session_id, cfg.max_file_bytes)
    stats = SessionStats()
    deadline = clock_ms() + int(cfg.duration_s * 1000) if cfg.duration_s else None
    attempt = 0
    try:
        while True:
            if deadline is not None and clock_ms() >= deadline:
                break
            try:
                conn = connect(cfg.url)
            except (WsError, OSError) as exc:
                stats.errors += 1
                writer.write({"received_ms": clock_ms(), "event": "connect_failed", "detail": type(exc).__name__})
                attempt += 1
                if attempt > cfg.max_reconnects:
                    writer.write({"received_ms": clock_ms(), "event": "reconnect_budget_exhausted"})
                    break
                sleep(min(cfg.backoff_s * 2 ** (attempt - 1), cfg.backoff_cap_s))
                continue
            writer.write({"received_ms": clock_ms(), "event": "connected", "attempt": attempt})
            try:
                conn.send_text(json.dumps({"id": 1, "connect": {}}))
                for i, channel in enumerate(cfg.channels, start=2):
                    conn.send_text(json.dumps({"id": i, "subscribe": {"channel": channel}}))
                attempt = 0
                while True:
                    if deadline is not None and clock_ms() >= deadline:
                        conn.close_quietly()
                        writer.write({"received_ms": clock_ms(), "event": "stopped_by_duration"})
                        return _finish(stats, writer)
                    kind, text = conn.recv_message()
                    if kind == "close":
                        writer.write({"received_ms": clock_ms(), "event": "server_close", "raw": text})
                        break
                    event, ok = _classify(text)
                    if event == "ping_or_empty":
                        conn.send_text("{}")  # Centrifugo keepalive reply, required within 25 s
                    stats.frames += 1
                    stats.publication_frames += event == "publication"
                    writer.write({"received_ms": clock_ms(), "event": event, "parsed": ok, "raw": text})
            except (WsError, OSError, UnicodeDecodeError) as exc:
                stats.errors += 1
                writer.write({"received_ms": clock_ms(), "event": "disconnected", "detail": type(exc).__name__})
            finally:
                conn.close_quietly()
            stats.reconnects += 1
            if stats.reconnects > cfg.max_reconnects:
                writer.write({"received_ms": clock_ms(), "event": "reconnect_budget_exhausted"})
                break
            sleep(min(cfg.backoff_s, cfg.backoff_cap_s))
        return _finish(stats, writer)
    finally:
        writer.close()


def _finish(stats: SessionStats, writer: RawWriter) -> SessionStats:
    stats.files = sorted({str(p) for p in writer.out_dir.glob(f"{writer.session_id}_*.jsonl")})
    return stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--channels", nargs="+", required=True)
    parser.add_argument("--hours", type=float, default=None)
    parser.add_argument("--out-dir", type=Path, default=Path("recordings/nobitex/websocket"))
    parser.add_argument("--url", default=WS_URL)
    args = parser.parse_args(argv)
    cfg = RecorderConfig(channels=args.channels, out_dir=args.out_dir, url=args.url,
                         duration_s=args.hours * 3600 if args.hours else None)
    stats = run(cfg)
    print(json.dumps({"frames": stats.frames, "publication_frames": stats.publication_frames,
                      "reconnects": stats.reconnects,
                      "errors": stats.errors, "files": stats.files}, indent=2))
    return 0 if stats.publication_frames else 1


if __name__ == "__main__":
    raise SystemExit(main())
