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


# Approved 2026-11-22 (owner): the MVP entry point reads the environment ONCE to build a
# non-secret LUNA_* configuration. Scope is pinned by the tests below; any other read still fails.
ENV_READ_EXEMPT = ("mvp", "__main__.py", "environment secret read")  # (parent dir, file, rule label)

# Dashboard access authentication is not an exchange API credential. Permit only the exact
# HTTP header literal in these two read-only dashboard files; all other key/signing patterns
# remain forbidden throughout the package.
DASHBOARD_AUTH_HEADER_EXEMPTIONS = {
    ("mvp", "web.py", "api key / token / signing"): {"Authorization"},
    ("mvp", "dashboard_page.py", "api key / token / signing"): {"Authorization"},
}


def _sources():
    return [p for p in SRC.rglob("*.py") if "__pycache__" not in p.parts]


def test_no_forbidden_pattern_in_package_source():
    hits = []
    for path in _sources():
        text = path.read_text(encoding="utf-8")
        for label, pattern in FORBIDDEN.items():
            if (path.parent.name, path.name, label) == ENV_READ_EXEMPT:
                continue
            for match in pattern.finditer(text):
                allowed = DASHBOARD_AUTH_HEADER_EXEMPTIONS.get((path.parent.name, path.name, label), set())
                if match.group(0) in allowed:
                    continue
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


def test_env_read_is_confined_to_mvp_entrypoint_and_luna_keys():
    env_files = [p for p in _sources() if re.search(r"os\.environ|os\.getenv", p.read_text(encoding="utf-8"))]
    assert [p.relative_to(SRC).as_posix() for p in env_files] == ["mvp/__main__.py"]
    main_text = (SRC / "mvp" / "__main__.py").read_text(encoding="utf-8")
    assert len(re.findall(r"os\.environ|os\.getenv", main_text)) == 1
    config_text = (SRC / "mvp" / "config.py").read_text(encoding="utf-8")
    keys = re.findall(r"""(?:env\.get\(|_dec\(env, )\s*["']([A-Z_]+)["']""", config_text)
    assert keys, "config must read at least one key"
    assert all(k.startswith("LUNA_") for k in keys), keys


# tools/ holds read-only recorders and offline analysers. The same standing rules apply, with the
# public WebSocket host added to the allow list. They read no environment variables.
TOOLS = Path(__file__).resolve().parents[1] / "tools"
TOOLS_ALLOWED_HOSTS = {"apiv2.nobitex.ir", "ws.nobitex.ir"}


def _tool_sources():
    return [p for p in TOOLS.rglob("*.py") if "__pycache__" not in p.parts]


def test_tools_have_no_forbidden_pattern():
    hits = []
    for path in _tool_sources():
        text = path.read_text(encoding="utf-8")
        for label, pattern in FORBIDDEN.items():
            for match in pattern.finditer(text):
                line = text.count("\n", 0, match.start()) + 1
                hits.append(f"{path.relative_to(TOOLS).as_posix()}:{line} {label}: {match.group(0)!r}")
    assert not hits, "standing rule crossed in tools/:\n" + "\n".join(hits)


def test_tools_hosts_are_on_the_allow_list():
    hosts = set()
    for path in _tool_sources():
        hosts |= {m.group(1) for m in re.finditer(r"(?:https?|wss?)://([A-Za-z0-9.-]+)", path.read_text(encoding="utf-8"))}
    assert hosts <= TOOLS_ALLOWED_HOSTS, f"unexpected host(s) in tools/: {sorted(hosts - TOOLS_ALLOWED_HOSTS)}"
