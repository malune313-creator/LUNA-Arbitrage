import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "nobitex_latency_benchmark"))
import bench  # noqa: E402


def test_percentile_nearest_rank():
    values = [float(v) for v in range(1, 101)]  # 1..100
    assert bench.percentile(values, 50) == 50
    assert bench.percentile(values, 95) == 95
    assert bench.percentile(values, 99) == 99
    assert bench.percentile([7.0], 99) == 7.0


def test_summary_counts_failures_against_all_attempts():
    s = bench.summarize([10.0, 20.0, 30.0], total=6, timeouts=2, http_errors=1)
    assert s["successes"] == 3 and s["success_ratio"] == 0.5
    assert s["timeout_ratio"] == pytest.approx(2 / 6)
    assert s["http_error_ratio"] == pytest.approx(1 / 6)
    assert s["p50_ms"] == 20.0 and s["min_ms"] == 10.0 and s["max_ms"] == 30.0


def test_summary_without_successes_has_no_latency_fields():
    s = bench.summarize([], total=2, timeouts=2, http_errors=0)
    assert "p50_ms" not in s and s["success_ratio"] == 0


class Resp:
    def __init__(self, body, status=200):
        self.status, self._body = status, body
    def read(self):
        return self._body
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False


def _clock():
    t = {"now": 0.0}
    def tick():
        t["now"] += 0.010  # every clock read advances 10 ms, so each call lasts 10 ms
        return t["now"]
    return tick


def test_run_records_success_and_failures_and_paces_requests():
    calls = []
    ok_body = json.dumps({"status": "ok", "bids": [], "asks": []}).encode()
    def opener(request, timeout):
        calls.append(request.full_url)
        if len(calls) == 2:
            raise TimeoutError("boom")
        if len(calls) == 3:
            return Resp(b'{"status":"failed"}')
        return Resp(ok_body)
    sleeps = []
    rows, summary = bench.run("btcirt", 4, 0.25, opener=opener, clock=_clock(), sleep=sleeps.append)
    assert all(url.endswith("/v3/orderbook/BTCIRT") for url in calls)
    assert [r["error"] for r in rows] == ["", "timeout", "payload status not ok", ""]
    assert summary["attempts"] == 4 and summary["successes"] == 2
    assert summary["timeout_ratio"] == 0.25 and summary["http_error_ratio"] == 0.25
    assert sleeps == [0.25, 0.25, 0.25]  # no sleep after the last request


def test_run_rejects_unsafe_pacing_and_bad_symbol():
    with pytest.raises(ValueError, match="300 requests"):
        bench.run("BTCIRT", 2, 0.1, opener=lambda *a, **k: None)
    with pytest.raises(ValueError):
        bench.run("BTC/IRT", 2, 0.5, opener=lambda *a, **k: None)
    with pytest.raises(ValueError):
        bench.run("BTCIRT", 0, 0.5, opener=lambda *a, **k: None)


def test_write_outputs_creates_csv_and_json(tmp_path):
    rows, summary = bench.run("BTCIRT", 1, 0.5,
                              opener=lambda *a, **k: Resp(b'{"status":"ok"}'),
                              clock=_clock(), sleep=lambda s: None)
    bench.write_outputs(rows, summary, tmp_path)
    assert (tmp_path / "latency_samples.csv").read_text().startswith("index,wall_ms")
    assert json.loads((tmp_path / "latency_summary.json").read_text())["successes"] == 1
