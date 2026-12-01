"""Dashboard is read-only; data APIs use bearer auth; health probes are split."""
from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from luna.mvp.config import MvpConfig
from luna.mvp.web import make_handler


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.setenv("LUNA_SECRET_TEST_VALUE", "do-not-leak")
    cfg = MvpConfig(state_dir=tmp_path, base_url="https://example.invalid", dashboard_token="tok-123")
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(cfg))
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    yield srv, cfg
    srv.shutdown()
    srv.server_close()


def _url(srv, path):
    host, port = srv.server_address[:2]
    return f"http://{host}:{port}{path}"


def _request(srv, path, token="tok-123", method="GET", data=None):
    headers = {}
    if token:
        headers["Authorization"] = "Bearer " + token
    return urllib.request.Request(_url(srv, path), headers=headers, method=method, data=data)


def test_public_shell_and_protected_status_placeholder(server):
    srv, _ = server
    with urllib.request.urlopen(_url(srv, "/")) as r:
        body = r.read().decode()
        assert r.status == 200
        assert "PAPER ONLY" in body
        assert r.headers["X-Content-Type-Options"] == "nosniff"
        assert r.headers["X-Frame-Options"] == "DENY"
        assert "frame-ancestors 'none'" in r.headers["Content-Security-Policy"]
    with urllib.request.urlopen(_request(srv, "/api/status")) as r:
        assert b"no-data" in r.read()


def test_status_and_trades_served_from_state(server):
    srv, cfg = server
    (cfg.state_dir / "status.json").write_text('{"status":"running","paper_only":true}', encoding="utf-8")
    (cfg.state_dir / "ledger.json").write_text('{"trades":[{"ts":1,"origin":"IRT"}]}', encoding="utf-8")
    with urllib.request.urlopen(_request(srv, "/api/status")) as r:
        assert b'"running"' in r.read()
    with urllib.request.urlopen(_request(srv, "/api/trades")) as r:
        assert b'"origin": "IRT"' in r.read() or b'"origin":"IRT"' in r.read()


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
def test_writes_are_refused(server, method):
    srv, _ = server
    req = _request(srv, "/api/status", method=method, data=b"{}")
    with pytest.raises(urllib.error.HTTPError) as err:
        urllib.request.urlopen(req)
    assert err.value.code == 405


def test_no_secret_or_env_in_responses(server):
    srv, _ = server
    for path in ("/", "/api/status", "/api/trades"):
        with urllib.request.urlopen(_request(srv, path)) as r:
            assert b"do-not-leak" not in r.read()


def test_data_api_requires_header_and_rejects_query_token(server):
    srv, _ = server
    for req in (
        urllib.request.Request(_url(srv, "/api/status")),
        urllib.request.Request(_url(srv, "/api/status"), headers={"Authorization": "Bearer wrong"}),
        urllib.request.Request(_url(srv, "/api/status?token=tok-123")),
    ):
        with pytest.raises(urllib.error.HTTPError) as err:
            urllib.request.urlopen(req)
        assert err.value.code == 401
    with urllib.request.urlopen(_url(srv, "/healthz")) as r:
        assert r.status == 200 and r.read() == b"ok"


def test_readyz_requires_a_recent_running_snapshot(server):
    srv, cfg = server
    with pytest.raises(urllib.error.HTTPError) as err:
        urllib.request.urlopen(_url(srv, "/readyz"))
    assert err.value.code == 503

    now = int(time.time() * 1000)
    healthy = {"status": "running", "generated_ms": now,
               "last_snapshot": {"received_ms": now}}
    (cfg.state_dir / "status.json").write_text(json.dumps(healthy), encoding="utf-8")
    with urllib.request.urlopen(_url(srv, "/readyz")) as r:
        assert r.status == 200 and r.read() == b"ready"

    stale = {"status": "running", "generated_ms": now - 120_000,
             "last_snapshot": {"received_ms": now - 120_000}}
    (cfg.state_dir / "status.json").write_text(json.dumps(stale), encoding="utf-8")
    with pytest.raises(urllib.error.HTTPError) as err:
        urllib.request.urlopen(_url(srv, "/readyz"))
    assert err.value.code == 503


def test_config_requires_token_off_loopback(tmp_path):
    from luna.mvp.config import ConfigError
    with pytest.raises(ConfigError):
        MvpConfig(state_dir=tmp_path, base_url="https://example.invalid", dashboard_host="0.0.0.0")
    MvpConfig(state_dir=tmp_path, base_url="https://example.invalid", dashboard_host="0.0.0.0",
              dashboard_token="x")


def test_dashboard_tracks_paper_service_snapshots_and_closed_rules_gate(server):
    from luna.mvp.service import LunaService
    from test_mvp_service import _payload

    srv, cfg = server
    with urllib.request.urlopen(_url(srv, "/healthz"), timeout=5) as response:
        assert response.status == 200
    with pytest.raises(urllib.error.HTTPError) as error:
        urllib.request.urlopen(_url(srv, "/readyz"), timeout=5)
    assert error.value.code == 503
    error.value.close()

    now = int(time.time() * 1000)
    service = LunaService(cfg, clock_ms=lambda: now)
    try:
        for received_ms in (now - 1000, now):
            service.step(_payload(), received_ms)
            with urllib.request.urlopen(_url(srv, "/readyz"), timeout=5) as response:
                assert response.read() == b"ready"
            with urllib.request.urlopen(_request(srv, "/api/status"), timeout=5) as response:
                status = json.load(response)
            assert status["last_snapshot"]["received_ms"] == received_ms
            assert status["paper_only"] is True
            assert status["execution_blocked_reason"].startswith("NO_VERIFIED_MARKET_RULES")
        with urllib.request.urlopen(_request(srv, "/api/trades"), timeout=5) as response:
            assert json.load(response) == {"paper_only": True, "trades": []}
    finally:
        service.close()
