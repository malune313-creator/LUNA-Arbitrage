"""Read-only recorder for Nobitex GET /v3/orderbook/all (public, no credentials).

Writes one JSON object per line, the same shape the analysis scripts read:
  {"source", "received_ms", "request_start_ms", "request_end_ms", "payload"}

Rules:
- GET only, no auth headers, no keys, no order endpoints.
- HTTPS only unless allow_http is set (tests use a local server).
- Interval >= 1 s and a sliding request budget cap the request rate.
- A rate-limit reply is honored: sleep for the requested backOff, capped by
  max_backoff_seconds. Payloads whose status is not "ok" are errors, not records.
- Too many consecutive failures stop the recorder with RecorderStopped.
- Files rotate hourly (UTC). Each line is flushed as written.
"""
from __future__ import annotations

import http.client
import json
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, IO
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from luna.nobitex_rest import (
    BASE_URL,
    NobitexRateLimited,
    NobitexRestError,
    _rate_limit_backoff,
    _safe_json,
    _wait_seconds,
)
from luna.request_budget import RequestBudgetExceeded, RequestBudgetPolicy, SlidingWindowRequestBudget

SOURCE = "nobitex_v3_orderbook_all"
PATH = "/v3/orderbook/all"


class RecorderStopped(RuntimeError):
    """Raised when the recorder gives up after too many consecutive failures."""


@dataclass(frozen=True, slots=True)
class RecorderConfig:
    out_dir: Path
    base_url: str = BASE_URL
    interval_seconds: float = 5.0
    timeout_seconds: float = 5.0
    max_backoff_seconds: float = 30.0
    max_consecutive_failures: int = 20
    max_requests_per_minute: int = 60
    allow_http: bool = False
    user_agent: str = "LUNA-Recorder/1.0"

    def __post_init__(self) -> None:
        parsed = urlparse(self.base_url)
        if parsed.scheme not in ("https", "http") or not parsed.netloc:
            raise ValueError("base_url must be an absolute http(s) URL")
        if parsed.scheme == "http" and not self.allow_http:
            raise ValueError("plain http is refused unless allow_http is set")
        if self.interval_seconds < 1.0:
            raise ValueError("interval_seconds must be at least 1.0")
        if self.timeout_seconds <= 0 or self.max_backoff_seconds < 0:
            raise ValueError("timeout must be positive and backoff non-negative")
        if self.max_consecutive_failures < 1:
            raise ValueError("max_consecutive_failures must be at least 1")
        if self.max_requests_per_minute < 1:
            raise ValueError("max_requests_per_minute must be at least 1")


def _utc_stamp(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _hour_key(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y%m%dT%H")


class Recorder:
    def __init__(
        self,
        config: RecorderConfig,
        *,
        opener: Callable = urlopen,
        clock_ms: Callable[[], int] = lambda: int(time.time() * 1000),
        sleep: Callable[[float], None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._config = config
        self._opener = opener
        self._clock_ms = clock_ms
        self._sleep = sleep
        self._budget = SlidingWindowRequestBudget(
            RequestBudgetPolicy(config.max_requests_per_minute, 60.0), monotonic
        )
        self._handle: IO[str] | None = None
        self._hour: str | None = None
        self.records_written = 0
        self.consecutive_failures = 0
        config.out_dir.mkdir(parents=True, exist_ok=True)

    def _fetch(self) -> tuple[dict, int, int]:
        url = self._config.base_url.rstrip("/") + PATH
        request = Request(url, headers={"Accept": "application/json", "User-Agent": self._config.user_agent},
                          method="GET")
        start = self._clock_ms()
        try:
            self._budget.acquire()
            with self._opener(request, timeout=self._config.timeout_seconds) as response:
                if response.status != 200:
                    raise NobitexRestError(f"Nobitex returned HTTP {response.status}")
                payload = json.loads(response.read().decode("utf-8"))
        except RequestBudgetExceeded as exc:
            raise NobitexRestError("local request budget exhausted") from exc
        except HTTPError as exc:
            backoff = _rate_limit_backoff(_safe_json(exc))
            if exc.code == 429 or backoff is not None:
                raise NobitexRateLimited(_wait_seconds(backoff)) from exc
            raise NobitexRestError(f"Nobitex HTTP error: {exc.code}") from exc
        except (URLError, TimeoutError, OSError, http.client.HTTPException) as exc:
            # IncompleteRead (truncated body) is an HTTPException, not OSError: count it as a failure (R-4 follow-up).
            raise NobitexRestError(f"Nobitex transport failure: {type(exc).__name__}") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise NobitexRestError("Nobitex returned invalid JSON") from exc
        end = self._clock_ms()
        backoff = _rate_limit_backoff(payload)
        if backoff is not None:
            raise NobitexRateLimited(_wait_seconds(backoff))
        if not isinstance(payload, dict) or payload.get("status") != "ok":
            raise NobitexRestError("Nobitex payload status is not ok")
        return payload, start, end

    def _write(self, payload: dict, start: int, end: int) -> None:
        hour = _hour_key(end)
        if self._handle is None or self._hour != hour:
            if self._handle is not None:
                self._handle.close()
            self._hour = hour
            path = self._config.out_dir / f"nobitex_orderbook_all_{_utc_stamp(end)}.jsonl"
            self._handle = path.open("a", encoding="utf-8")
        record = {"source": SOURCE, "received_ms": end, "request_start_ms": start,
                  "request_end_ms": end, "payload": payload}
        self._handle.write(json.dumps(record, separators=(",", ":")) + "\n")
        self._handle.flush()
        self.records_written += 1

    def poll_once(self) -> bool:
        """One poll. Returns True if a record was written. Raises nothing for normal failures."""
        try:
            payload, start, end = self._fetch()
        except NobitexRateLimited as exc:
            wait = min(max(exc.backoff_seconds, 0.0), self._config.max_backoff_seconds)
            self._sleep(wait)
            self.consecutive_failures += 1
            return False
        except NobitexRestError:
            self.consecutive_failures += 1
            return False
        self._write(payload, start, end)
        self.consecutive_failures = 0
        return True

    def run(self, *, max_polls: int | None = None) -> int:
        """Poll until max_polls attempts (if set). Returns records written. Raises RecorderStopped on repeated failure."""
        attempts = 0
        try:
            while max_polls is None or attempts < max_polls:
                self.poll_once()
                attempts += 1
                if self.consecutive_failures >= self._config.max_consecutive_failures:
                    raise RecorderStopped(f"{self.consecutive_failures} consecutive failures")
                if max_polls is None or attempts < max_polls:
                    self._sleep(self._config.interval_seconds)
        finally:
            self.close()
        return self.records_written

    def close(self) -> None:
        if self._handle is not None:
            self._handle.close()
            self._handle = None


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Record Nobitex /v3/orderbook/all (read-only, no keys).")
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--interval", type=float, default=5.0, help="seconds between polls (>= 1)")
    parser.add_argument("--max-polls", type=int, default=None, help="stop after N attempts (default: run until Ctrl+C)")
    args = parser.parse_args(argv)
    rec = Recorder(RecorderConfig(out_dir=args.out_dir, interval_seconds=args.interval))
    try:
        written = rec.run(max_polls=args.max_polls)
    except KeyboardInterrupt:
        rec.close()
        written = rec.records_written
    except RecorderStopped as exc:
        print(f"stopped: {exc}")
        return 1
    print(f"records written: {written}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
