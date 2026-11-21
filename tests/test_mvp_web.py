"""MVP dashboard is read-only: GET only, 405 on writes, security headers, no secrets exposed."""
from __future__ import annotations

import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from luna.mvp.config import MvpConfig
from luna.mvp.web import make_handler


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.setenv("LUNA_SECRET_TEST_VALUE", "do-not-leak")
    cfg = MvpConfig(state_dir=tmp_path, base_url="https://example.invalid")
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(cfg))
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    yield srv, cfg
    srv.shutdown()
    srv.server_close()


def _url(srv, path):
    host, port = srv.server_address[:2]
    return f"http://{host}:{port}{path}"


def test_get_root_and_status_placeholder(server):
    srv, _ = server
    with urllib.request.urlopen(_url(srv, "/")) as r:
        body = r.read().decode()
        assert r.status == 200
        assert "PAPER ONLY" in body
        assert r.headers["X-Content-Type-Options"] == "nosniff"
        assert "default-src 'none'" in r.headers["Content-Security-Policy"]
    with urllib.request.urlopen(_url(srv, "/api/status")) as r:
        assert b"no-data" in r.read()


def test_status_and_trades_served_from_state(server):
    srv, cfg = server
    (cfg.state_dir / "status.json").write_text('{"status":"running","paper_only":true}', encoding="utf-8")
    (cfg.state_dir / "ledger.json").write_text('{"trades":[{"ts":1,"origin":"IRT"}]}', encoding="utf-8")
    with urllib.request.urlopen(_url(srv, "/api/status")) as r:
        assert b'"running"' in r.read()
    with urllib.request.urlopen(_url(srv, "/api/trades")) as r:
        assert b'"origin": "IRT"' in r.read() or b'"origin":"IRT"' in r.read()


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
def test_writes_are_refused(server, method):
    srv, _ = server
    req = urllib.request.Request(_url(srv, "/api/status"), method=method, data=b"{}")
    with pytest.raises(urllib.error.HTTPError) as err:
        urllib.request.urlopen(req)
    assert err.value.code == 405


def test_no_secret_or_env_in_responses(server):
    srv, _ = server
    for path in ("/", "/api/status", "/api/trades"):
        with urllib.request.urlopen(_url(srv, path)) as r:
            assert b"do-not-leak" not in r.read()
