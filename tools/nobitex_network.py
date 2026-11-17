"""Immutable, explicit route configuration shared by Nobitex REST and WSS.

The proxy URL is intentionally excluded from repr output because it may contain
credentials. Direct mode explicitly bypasses ambient proxy environment variables.
"""
from dataclasses import dataclass, field
from urllib.parse import urlsplit
import urllib.request


@dataclass(frozen=True)
class NobitexNetworkRoute:
    mode: str = "direct"
    proxy_url: str = field(default=None, repr=False)

    def __post_init__(self):
        mode = self.mode.strip().lower() if isinstance(self.mode, str) else ""
        if mode not in ("direct", "fixed_proxy"):
            raise ValueError("route mode must be 'direct' or 'fixed_proxy'")
        object.__setattr__(self, "mode", mode)
        if mode == "direct":
            if self.proxy_url is not None:
                raise ValueError("direct route must not define proxy_url")
            return
        if not isinstance(self.proxy_url, str) or not self.proxy_url.strip():
            raise ValueError("fixed_proxy route requires a proxy URL")
        normalized_proxy = self.proxy_url.strip()
        object.__setattr__(self, "proxy_url", normalized_proxy)
        parsed = urlsplit(normalized_proxy)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError("proxy URL must use http:// or https:// and include a host")
        try:
            port = parsed.port
        except ValueError as exc:
            raise ValueError("proxy URL has an invalid port") from exc
        if port is not None and not (1 <= port <= 65535):
            raise ValueError("proxy URL port is out of range")
        if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
            raise ValueError("proxy URL must not contain a path, query or fragment")

    @classmethod
    def from_environment(cls, mode="direct", environ=None, variable="LUNA_NOBITEX_PROXY_URL"):
        """Resolve one proxy URL at startup; never rotate or fall back silently."""
        if mode == "direct":
            return cls(mode="direct")
        if mode != "fixed_proxy":
            raise ValueError("route mode must be 'direct' or 'fixed_proxy'")
        import os
        source = os.environ if environ is None else environ
        value = source.get(variable)
        if not value:
            raise ValueError(f"{variable} is required for fixed_proxy mode")
        return cls(mode="fixed_proxy", proxy_url=value)

    @property
    def centrifuge_proxy(self):
        # centrifuge-python explicitly documents None as direct/no env proxy.
        return None if self.mode == "direct" else self.proxy_url

    def build_rest_opener(self):
        # An explicit ProxyHandler mapping prevents urllib from consulting
        # ambient *_proxy variables or platform proxy settings.
        proxies = (
            {}
            if self.mode == "direct"
            else {"http": self.proxy_url, "https": self.proxy_url}
        )
        return urllib.request.build_opener(urllib.request.ProxyHandler(proxies))

    def __repr__(self):
        return f"NobitexNetworkRoute(mode={self.mode!r}, proxy_url=<redacted>)"
