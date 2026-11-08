from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol
from urllib.parse import urlparse

from .retry import RetryDecision, classify_http_status
from .security import PublicEndpointPolicy, SecurityPolicyError


class ResponseLike(Protocol):
    status_code: int
    headers: Any

    def json(self) -> Any: ...


class AsyncClientLike(Protocol):
    async def get(self, url: str, *, params: dict[str, str] | None = None, follow_redirects: bool = False) -> ResponseLike: ...

    async def aclose(self) -> None: ...


class PublicTransportError(RuntimeError):
    def __init__(self, status_code: int, decision: RetryDecision) -> None:
        super().__init__(f"public market-data request failed: HTTP {status_code} ({decision.reason})")
        self.status_code = status_code
        self.decision = decision


class InvalidPublicPayload(ValueError):
    pass


@dataclass(slots=True)
class AsyncPublicHttpTransport:
    """HTTPS GET-only transport. It deliberately performs no automatic retries."""

    policy: PublicEndpointPolicy
    timeout_seconds: float = 5.0
    max_connections: int = 20
    _client: AsyncClientLike | None = None
    _owns_client: bool = False

    def __post_init__(self) -> None:
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be > 0")
        if self.max_connections < 1:
            raise ValueError("max_connections must be >= 1")
        if self._client is None:
            try:
                import httpx
            except ImportError as exc:
                raise RuntimeError("install luna-data-fabric[http] to use the HTTP transport") from exc
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.timeout_seconds),
                limits=httpx.Limits(
                    max_connections=self.max_connections,
                    max_keepalive_connections=min(self.max_connections, 10),
                ),
                verify=True,
                follow_redirects=False,
                trust_env=False,
            )
            self._owns_client = True

    async def get_json(
        self,
        url: str,
        *,
        params: dict[str, str] | None = None,
    ) -> Any:
        self.policy.validate("GET", url)
        parsed = urlparse(url)
        if parsed.scheme != "https" or not parsed.hostname:
            raise SecurityPolicyError("only allowlisted HTTPS endpoints are permitted")
        assert self._client is not None
        response = await self._client.get(url, params=params, follow_redirects=False)
        status = int(response.status_code)
        if not 200 <= status < 300:
            retry_after = response.headers.get("Retry-After")
            raise PublicTransportError(
                status,
                classify_http_status(status, retry_after=retry_after),
            )
        try:
            return response.json()
        except Exception as exc:
            raise InvalidPublicPayload("response body is not valid JSON") from exc

    async def aclose(self) -> None:
        if self._owns_client and self._client is not None:
            await self._client.aclose()
            self._client = None
            self._owns_client = False
