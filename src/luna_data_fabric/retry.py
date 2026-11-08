from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime


@dataclass(frozen=True, slots=True)
class RetryDecision:
    retryable: bool
    failover_eligible: bool
    retry_after_seconds: float | None
    reason: str


def parse_retry_after(value: str | None, *, now: datetime | None = None) -> float | None:
    if not value:
        return None
    try:
        return max(0.0, float(value.strip()))
    except ValueError:
        try:
            target = parsedate_to_datetime(value)
        except (TypeError, ValueError, OverflowError):
            return None
        if target.tzinfo is None:
            target = target.replace(tzinfo=timezone.utc)
        current = now or datetime.now(timezone.utc)
        return max(0.0, (target - current).total_seconds())


def classify_http_status(
    status_code: int,
    *,
    retry_after: str | None = None,
    now: datetime | None = None,
) -> RetryDecision:
    if status_code == 429:
        return RetryDecision(False, True, parse_retry_after(retry_after, now=now), "rate_limited")
    if status_code in (401, 403):
        return RetryDecision(False, True, None, "access_denied_operator_review")
    if 500 <= status_code <= 599:
        return RetryDecision(True, True, None, "upstream_server_error")
    if 400 <= status_code <= 499:
        return RetryDecision(False, False, None, "client_or_contract_error")
    if 200 <= status_code <= 299:
        return RetryDecision(False, False, None, "success")
    return RetryDecision(False, False, None, "unexpected_status")
