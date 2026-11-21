"""R-5 regression guard for the standing rules: paper-only, read-only public data, no keys, no orders.

Scans the package source. A failure means a change crossed a standing rule; it needs an explicit
approval and a G3 review before the guard is relaxed.
"""
import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "luna"
ALLOWED_HOSTS = {"apiv2.nobitex.ir"}
FORBIDDEN = {
    "non-GET HTTP method": re.compile(r"""method\s*=\s*["'](?!GET["'])[A-Z]+["']|["'](POST|PUT|DELETE|PATCH)["']"""),
    "api key / token / signing": re.compile(r"api[_-]?key|authorization|hmac|\bsignature\b|api[_-]?secret|secret[_-]?key", re.IGNORECASE),
    "environment secret read": re.compile(r"os\.environ|os\.getenv"),
    "order or withdrawal endpoint": re.compile(r"/v\d+/(order|withdraw|cancel|trade)(?![a-z])", re.IGNORECASE),
}


def _sources():
    return [p for p in SRC.rglob("*.py") if "__pycache__" not in p.parts]


def test_no_forbidden_pattern_in_package_source():
    hits = []
    for path in _sources():
        text = path.read_text(encoding="utf-8")
        for label, pattern in FORBIDDEN.items():
            for match in pattern.finditer(text):
                line = text.count("\n", 0, match.start()) + 1
                hits.append(f"{path.name}:{line} {label}: {match.group(0)!r}")
    assert not hits, "standing rule crossed:\n" + "\n".join(hits)


def test_every_url_host_is_on_the_allow_list():
    hosts = set()
    for path in _sources():
        for m in re.finditer(r"https?://([A-Za-z0-9.-]+)", path.read_text(encoding="utf-8")):
            hosts.add(m.group(1))
    assert hosts <= ALLOWED_HOSTS, f"unexpected host(s): {sorted(hosts - ALLOWED_HOSTS)}"


def test_the_rest_client_only_issues_get():
    text = (SRC / "nobitex_rest.py").read_text(encoding="utf-8")
    assert 'method="GET"' in text
