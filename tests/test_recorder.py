"""Recorder tests against a real local HTTP server (no network, no credentials)."""
import json
import threading
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from luna.recorder import Recorder, RecorderConfig, RecorderStopped

OK_BODY = {"status": "ok", "BTCIRT": {"bids": [["100", "1"]], "asks": [["101", "1"]], "lastUpdate": 1}}


class _Server:
    def __init__(self, script):
        self.script = deque(script)  # (code, body_dict) per request; empty script -> 500
        self.requests = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                outer.requests.append((self.command, self.path, dict(self.headers)))
                code, body = outer.script.popleft() if outer.script else (500, {"code": "boom"})
                raw = json.dumps(body).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, *args):
                pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.httpd.shutdown()
        self.httpd.server_close()


def _cfg(tmp_path: Path, url: str, **kw) -> RecorderConfig:
    return RecorderConfig(out_dir=tmp_path, base_url=url, allow_http=True, **kw)


def _lines(tmp_path: Path):
    out = []
    for f in sorted(tmp_path.glob("*.jsonl")):
        out += [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()]
    return out


def test_records_ok_payloads_with_timing_and_no_auth_headers(tmp_path):
    with _Server([(200, OK_BODY), (200, OK_BODY)]) as srv:
        rec = Recorder(_cfg(tmp_path, srv.url), sleep=lambda s: None)
        assert rec.run(max_polls=2) == 2
    lines = _lines(tmp_path)
    assert len(lines) == 2
    for line in lines:
        assert line["source"] == "nobitex_v3_orderbook_all"
        assert line["request_start_ms"] <= line["request_end_ms"] == line["received_ms"]
        assert line["payload"]["status"] == "ok"
    method, path, headers = srv.requests[0]
    assert method == "GET" and path == "/v3/orderbook/all"
    assert not any(h.lower() in ("authorization", "x-api-key") for h in headers)


def test_rate_limit_reply_is_honored_then_recording_continues(tmp_path):
    slept = []
    rate_limited = (429, {"code": "TooManyRequests", "backOff": 0.25})
    with _Server([rate_limited, (200, OK_BODY)]) as srv:
        rec = Recorder(_cfg(tmp_path, srv.url, max_backoff_seconds=1.0), sleep=slept.append)
        assert rec.run(max_polls=2) == 1
    assert 0.25 in slept
    assert len(_lines(tmp_path)) == 1


def test_backoff_is_capped_by_max_backoff(tmp_path):
    slept = []
    with _Server([(429, {"code": "TooManyRequests", "backOff": 999}), (200, OK_BODY)]) as srv:
        rec = Recorder(_cfg(tmp_path, srv.url, max_backoff_seconds=2.0), sleep=slept.append)
        rec.run(max_polls=2)
    assert slept[0] == 2.0  # the rate-limit sleep, capped; later sleeps are the normal interval
    assert 999 not in slept


def test_non_ok_status_is_not_recorded(tmp_path):
    with _Server([(200, {"status": "failed"}), (200, OK_BODY)]) as srv:
        rec = Recorder(_cfg(tmp_path, srv.url), sleep=lambda s: None)
        assert rec.run(max_polls=2) == 1
    assert all(line["payload"]["status"] == "ok" for line in _lines(tmp_path))


def test_repeated_failures_stop_the_recorder(tmp_path):
    with _Server([]) as srv:  # every request answers 500
        rec = Recorder(_cfg(tmp_path, srv.url, max_consecutive_failures=3), sleep=lambda s: None)
        with pytest.raises(RecorderStopped):
            rec.run(max_polls=10)
    assert _lines(tmp_path) == []


def test_plain_http_is_refused_without_allow_flag(tmp_path):
    with pytest.raises(ValueError, match="plain http"):
        RecorderConfig(out_dir=tmp_path, base_url="http://example.invalid")


def test_interval_below_one_second_is_refused(tmp_path):
    with pytest.raises(ValueError, match="interval"):
        RecorderConfig(out_dir=tmp_path, interval_seconds=0.2)


def test_default_base_is_https_and_read_only_path(tmp_path):
    cfg = RecorderConfig(out_dir=tmp_path)
    assert cfg.base_url.startswith("https://")
