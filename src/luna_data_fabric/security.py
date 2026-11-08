from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import unquote, urlparse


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
        if not parsed.hostname or parsed.hostname.lower() not in {
            host.lower() for host in self.allowed_hosts
        }:
            raise SecurityPolicyError("host is not allowlisted")
        if parsed.username or parsed.password:
            raise SecurityPolicyError("URL user-info is forbidden")
        try:
            if parsed.port not in (None, 443):
                raise SecurityPolicyError("only the standard HTTPS port is permitted")
        except ValueError as exc:
            raise SecurityPolicyError("invalid URL port") from exc
        if parsed.fragment:
            raise SecurityPolicyError("URL fragments are forbidden")

        path = unquote(unquote(parsed.path))
        if "\\" in path or "//" in path or any(
            segment in {".", ".."} for segment in path.split("/")
        ):
            raise SecurityPolicyError("ambiguous or traversing URL path is forbidden")

        allowed = False
        for prefix in self.allowed_path_prefixes:
            base = prefix.rstrip("/")
            if path == base or path.startswith(base + "/"):
                allowed = True
                break
        if not allowed:
            raise SecurityPolicyError("path is not allowlisted")

        lowered = path.lower()
        forbidden = ("/private", "/account", "/orders", "/withdraw", "/deposit", "/cancel")
        if any(part in lowered for part in forbidden):
            raise SecurityPolicyError("private or write-capable path is forbidden")
