import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import nobitex_public_capture as cap


def test_build_requests_contains_only_public_get_routes():
    reqs = cap.build_requests(("BTCIRT", "BTCUSDT"))
    assert len(reqs) == 7
    assert all(url.startswith("https://apiv2.nobitex.ir/") for _, url in reqs)
    assert not any("market/orders/add" in url for _, url in reqs)


def test_invalid_symbol_rejected():
    try:
        cap.build_requests(("BTC/IRT",))
    except ValueError:
        pass
    else:
        raise AssertionError("unsafe symbol accepted")


def test_fetch_parses_http_200_api_failure(monkeypatch):
    class Response:
        status = 200
        headers = {"Content-Type": "application/json"}
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def read(self): return b'{"status":"failed","code":"TooManyRequests","backOff":12}'
    monkeypatch.setattr(cap.urllib.request, "urlopen", lambda *a, **k: Response())
    result = cap.fetch("https://apiv2.nobitex.ir/v2/options")
    assert result["http_status"] == 200
    assert result["api_status"] == "failed"
    assert result["back_off_seconds"] == 12
    body = b'{"status":"failed","code":"TooManyRequests","backOff":12}'
    assert result["sha256"] == hashlib.sha256(body).hexdigest()


def test_capture_writes_raw_manifest_and_hashes(tmp_path, monkeypatch):
    bodies = [b'{"status":"ok","nobitex":{}}'] * 5
    def fake_fetch(url, timeout):
        body = bodies.pop(0)
        return {"request_started_at_utc":"2026-01-01T00:00:00Z",
                "response_received_at_utc":"2026-01-01T00:00:00Z", "duration_ms":1.0,
                "http_status":200,"headers":{},"api_status":"ok","api_code":None,
                "back_off_seconds":None,"parse_error":None,"body":body,
                "sha256":hashlib.sha256(body).hexdigest()}
    monkeypatch.setattr(cap, "fetch", fake_fetch)
    monkeypatch.setattr(cap.time, "sleep", lambda _: None)
    out = tmp_path / "capture"
    result = cap.capture(out, ("BTCIRT",), pause_seconds=1.1)
    assert result["accepted_count"] == 5
    assert (out / "manifest.json").exists()
    assert (out / "SHA256SUMS.txt").exists()
    assert json.loads((out / "manifest.json").read_text())["write_endpoints_used"] is False


def test_capture_refuses_existing_directory(tmp_path):
    out = tmp_path / "exists"
    out.mkdir()
    try:
        cap.capture(out, ("BTCIRT",))
    except FileExistsError:
        pass
    else:
        raise AssertionError("existing output directory was overwritten")
