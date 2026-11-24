"""Dashboard page rules: no innerHTML, no external resources, current wording, script parses."""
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
    # Only the SVG namespace URL may appear; no network fetches are coded in the page.
    urls = set(re.findall(r'https?://[^\s"\')]+', PAGE))
    assert urls <= {"http://www.w3.org/2000/svg"}, urls


def test_page_has_current_wording_and_execution_card():
    assert "UNVERIFIED placeholder" not in PAGE
    for element_id in ("execBadge", "execReason", "feedWs", "feedFresh", "chartIrt", "chartUsdt"):
        assert f'id="{element_id}"' in PAGE, element_id
    assert "PAPER ONLY" in PAGE


def test_page_script_is_valid_javascript():
    node = shutil.which("node")
    if node is None:
        pytest.skip("node not installed")
    script = PAGE.split("<script>", 1)[1].split("</script>", 1)[0]
    result = subprocess.run([node, "--check", "-"], input=script, text=True, capture_output=True, timeout=30)
    assert result.returncode == 0, result.stderr
