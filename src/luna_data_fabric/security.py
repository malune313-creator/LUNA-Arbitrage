from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlparse


class SecurityPolicyError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class PublicEndpointPolicy:
    allowed_hosts: frozenset[str]
    allowed_path_prefixes: tuple[str, ...]

    def validate(self, method: str, url: str) -> None:
        if method.upper() != "GET":
            raise SecurityPolicyError("only public GET requests are permitted")
        parsed = urlparse(url)
        if parsed.scheme != "https":
            raise SecurityPolicyError("HTTPS is required")
        if not parsed.hostname or parsed.hostname.lower() not in self.allowed_hosts:
            raise SecurityPolicyError("host is not allowlisted")
        if parsed.username or parsed.password:
            raise SecurityPolicyError("URL user-info is forbidden")
        if not any(parsed.path.startswith(prefix) for prefix in self.allowed_path_prefixes):
            raise SecurityPolicyError("path is not allowlisted")
        lowered = parsed.path.lower()
        forbidden = ("/private", "/account", "/orders", "/withdraw", "/deposit", "/cancel")
        if any(part in lowered for part in forbidden):
            raise SecurityPolicyError("private or write-capable path is forbidden")
