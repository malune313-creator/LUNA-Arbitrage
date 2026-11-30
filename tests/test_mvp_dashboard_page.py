"""Dashboard page rules: no innerHTML/external resources; safe token handling and valid JS."""
from __future__ import annotations

import re
import shutil
import subprocess

import pytest

from luna.mvp.dashboard_page import PAGE


def test_page_uses_no_innerhtml_and_no_external_resources():
    assert "innerHTML" not in PAGE
    assert not re.search(r'<script[^>]+src=', PAGE)
    assert not re.search(r'<link[^>]+href=', PAGE)
    urls = set(re.findall(r"""https?://[^ \t\r\n"')]+""", PAGE))
    assert urls <= {"http://www.w3.org/2000/svg"}, urls


def test_page_has_runtime_mode_and_bearer_auth_contract():
    assert 'id="runtimeMode"' in PAGE
    assert "SIMULATED RULES" in PAGE
    assert "sessionStorage.getItem" in PAGE
    assert "history.replaceState" in PAGE
    assert '"Authorization": "Bearer " + TOKEN' in PAGE
    assert "token=" not in PAGE
    assert "PAPER ONLY" in PAGE
    assert "No live orders are sent" in PAGE
    assert "ws_fallback_reason" in PAGE
    assert "WebSocket fallback:" in PAGE


def test_page_script_is_valid_javascript():
    node = shutil.which("node")
    if node is None:
        pytest.skip("node not installed")
    script = PAGE.split("<script>", 1)[1].split("</script>", 1)[0]
    result = subprocess.run([node, "--check", "-"], input=script, text=True, capture_output=True, timeout=30)
    assert result.returncode == 0, result.stderr
