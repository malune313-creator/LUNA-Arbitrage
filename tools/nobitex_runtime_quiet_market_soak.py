#!/usr/bin/env python3
"""Ten-minute public Nobitex publication-suppressed live soak.

The real WebSocket connection and SDK heartbeat remain active, but all order-book
publications are intentionally consumed and withheld from the runtime after
bootstrap. Periodic REST anti-entropy must keep the canonical book consistent.
This is NOT proof that the exchange itself was quiet during the interval.
"""
import asyncio
import json
import tempfile
import time
import urllib.request
from decimal import Decimal, InvalidOperation
from datetime import datetime, timezone

from core_market_data.feed_lifecycle import FeedState
from core_market_data.integrity import StreamIntegrityMonitor
from core_market_data.storage import SQLiteEventStore
from tools.nobitex_adapter import NobitexAdapter
from tools.nobitex_feed_runtime import NobitexFeedRuntime

SOAK_SECONDS = 600
ANTI_ENTROPY_INTERVAL_SECONDS = 60
MIN_ANTI_ENTROPY_SUCCESSES = 8
BOOTSTRAP_DEADLINE_SECONDS = 90
STABILITY_PREFLIGHT_SECONDS = 120
STABILITY_SAMPLE_SECONDS = 10
MAX_STABILITY_CANDIDATES = 10


def emit(stage, **fields):
    print(json.dumps({
        "time_utc": datetime.now(timezone.utc).isoformat(),
        "stage": stage,
        **fields,
    }, ensure_ascii=False, default=str), flush=True)


def book_fingerprint(snapshot):
    return (
        tuple((str(level[0]), str(level[1])) for level in snapshot.bids),
        tuple((str(level[0]), str(level[1])) for level in snapshot.asks),
    )


def _fetch_public_book(symbol):
    return NobitexAdapter(timeout_seconds=12).get_orderbook(symbol)


def discover_low_turnover_irt_markets():
    """Return up to ten low-turnover IRT markets with valid two-sided books.

    volumeDst is compared only within IRT-quoted markets, avoiding comparisons
    between unlike quote-currency units. Book content is checked separately
    over a live stability window before one symbol is selected.
    """
    request = urllib.request.Request(
        "https://apiv2.nobitex.ir/market/stats",
        headers={"Accept": "application/json", "User-Agent": "LUNA-ReadOnly-Soak/1.0"},
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if not isinstance(payload, dict) or payload.get("status") != "ok":
        raise RuntimeError("Nobitex public market stats returned an invalid response")
    stats = payload.get("stats")
    if not isinstance(stats, dict):
        raise RuntimeError("Nobitex public market stats did not contain a stats object")

    candidates = []
    for market_key, item in stats.items():
        if not isinstance(market_key, str) or not isinstance(item, dict):
            continue
        parts = market_key.lower().split("-")
        if len(parts) != 2 or parts[1] != "rls":
            continue
        if item.get("isClosed") is not False:
            continue
        try:
            turnover = Decimal(str(item.get("volumeDst")))
        except (InvalidOperation, TypeError, ValueError):
            continue
        if not turnover.is_finite() or turnover < 0:
            continue
        candidates.append((turnover, parts[0].upper() + "IRT"))

    if not candidates:
        raise RuntimeError("No open IRT-quoted market with valid public turnover stats")
    candidates.sort(key=lambda item: (item[0] == 0, item[0], item[1]))

    validated = []
    rejected = []
    for turnover, symbol in candidates[:30]:
        try:
            snapshot = _fetch_public_book(symbol)
            if not snapshot.bids or not snapshot.asks:
                raise ValueError("order book must contain both bids and asks")
            fingerprint = book_fingerprint(snapshot)
            validated.append((turnover, symbol, fingerprint))
            emit(
                "LOW_TURNOVER_MARKET_CANDIDATE_VALIDATED",
                symbol=symbol,
                quote_turnover_24h=str(turnover),
                bid_levels=len(snapshot.bids),
                ask_levels=len(snapshot.asks),
            )
            if len(validated) >= MAX_STABILITY_CANDIDATES:
                break
        except Exception as exc:
            rejected.append({"symbol": symbol, "error": f"{type(exc).__name__}: {exc}"})
            emit(
                "LOW_TURNOVER_MARKET_CANDIDATE_REJECTED",
                symbol=symbol,
                reason=f"{type(exc).__name__}: {exc}",
            )

    if not validated:
        raise RuntimeError(
            "No valid two-sided order book found in the 30 lowest-turnover IRT markets; "
            f"rejected={rejected}"
        )
    return validated, len(candidates), len(rejected)


async def select_stable_low_turnover_market():
    candidates, candidate_count, rejected_count = await asyncio.to_thread(
        discover_low_turnover_irt_markets
    )
    stable = {symbol: (turnover, fingerprint) for turnover, symbol, fingerprint in candidates}
    rounds = STABILITY_PREFLIGHT_SECONDS // STABILITY_SAMPLE_SECONDS
    for sample_number in range(1, rounds + 1):
        await asyncio.sleep(STABILITY_SAMPLE_SECONDS)
        symbols = list(stable)
        results = await asyncio.gather(
            *(asyncio.to_thread(_fetch_public_book, symbol) for symbol in symbols),
            return_exceptions=True,
        )
        for symbol, result in zip(symbols, results):
            if isinstance(result, BaseException):
                stable.pop(symbol, None)
                emit("STABILITY_CANDIDATE_REJECTED", symbol=symbol, reason=repr(result))
                continue
            if book_fingerprint(result) != stable[symbol][1]:
                stable.pop(symbol, None)
                emit(
                    "STABILITY_CANDIDATE_CHANGED",
                    symbol=symbol,
                    sample=sample_number,
                    reason="bid/ask content changed during preflight",
                )
        emit(
            "MARKET_STABILITY_PREFLIGHT_SAMPLE",
            sample=sample_number,
            total_samples=rounds,
            remaining_stable_candidates=len(stable),
        )
        if not stable:
            break

    if not stable:
        raise RuntimeError(
            f"No valid low-turnover IRT market remained unchanged for "
            f"{STABILITY_PREFLIGHT_SECONDS} seconds"
        )
    turnover, symbol = min(
        ((value[0], key) for key, value in stable.items()),
        key=lambda item: (item[0], item[1]),
    )
    return symbol, str(turnover), candidate_count, rejected_count, len(stable)


def exception_chain(error):
    chain = []
    seen = set()
    current = error
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        chain.append(f"{type(current).__name__}: {current}")
        current = current.__cause__ or current.__context__
    return chain


class PublicationSuppressionAdapter:
    """Keep the real socket/SDK stream alive while withholding every publication."""

    def __init__(self, delegate):
        self.delegate = delegate
        self.rest_calls = 0
        self.rest_successes = 0
        self.rest_failures = 0
        self.stream_attempts = 0
        self.suppressed_publications = 0

    def get_orderbook(self, symbol):
        self.rest_calls += 1
        try:
            snapshot = self.delegate.get_orderbook(symbol)
        except Exception:
            self.rest_failures += 1
            raise
        self.rest_successes += 1
        return snapshot

    async def stream_orderbook(self, symbol, on_state=None):
        self.stream_attempts += 1
        emit("SOAK_WEBSOCKET_STREAM_STARTED", attempt=self.stream_attempts, symbol=symbol)
        async for update in self.delegate.stream_orderbook(symbol, on_state=on_state):
            self.suppressed_publications += 1
            if self.suppressed_publications == 1:
                emit("FIRST_PUBLICATION_SUPPRESSED", symbol=symbol)
            # Deliberately do not yield: the runtime receives no WS book updates.
            # SDK ping/pong and transport supervision continue inside the client.
        if False:
            # Keep this method an async generator while forwarding no updates.
            yield None


async def run_soak():
    (
        symbol,
        selected_turnover,
        candidate_count,
        rejected_count,
        stable_candidate_count,
    ) = await select_stable_low_turnover_market()
    emit(
        "LOW_TURNOVER_MARKET_SELECTED",
        symbol=symbol,
        quote_currency="IRT",
        quote_turnover_24h=selected_turnover,
        candidate_count=candidate_count,
        rejected_candidates=rejected_count,
        stable_candidates=stable_candidate_count,
        preflight_stability_seconds=STABILITY_PREFLIGHT_SECONDS,
    )
    with tempfile.TemporaryDirectory(prefix="luna-nobitex-quiet-soak-") as tmp:
        store = SQLiteEventStore(f"{tmp}/events.sqlite3")
        adapter = PublicationSuppressionAdapter(NobitexAdapter(timeout_seconds=25))
        runtime = NobitexFeedRuntime(
            adapter=adapter,
            store=store,
            symbol=symbol,
            max_reconnects=0,
            subscription_timeout_seconds=20,
            anti_entropy_interval_seconds=ANTI_ENTROPY_INTERVAL_SECONDS,
        )
        runtime.bridge.pipeline.integrity = StreamIntegrityMonitor(
            max_future_skew_ms=180_000
        )
        task = asyncio.create_task(runtime.run(), name="nobitex-publication-suppressed-soak")
        try:
            bootstrap_deadline = time.monotonic() + BOOTSTRAP_DEADLINE_SECONDS
            while time.monotonic() < bootstrap_deadline:
                if task.done():
                    try:
                        await task
                    except Exception as exc:
                        emit("RUNTIME_STOPPED_BEFORE_BOOTSTRAP", exception_chain=exception_chain(exc))
                        raise
                    raise RuntimeError("runtime exited before initial LIVE_TRUSTED bootstrap")
                if runtime.bridge.lifecycle.state == FeedState.LIVE_TRUSTED:
                    break
                await asyncio.sleep(0.1)
            else:
                raise TimeoutError("initial LIVE_TRUSTED bootstrap deadline exceeded")

            start = time.monotonic()
            emit(
                "PUBLICATION_SUPPRESSED_SOAK_STARTED",
                duration_seconds=SOAK_SECONDS,
                anti_entropy_interval_seconds=ANTI_ENTROPY_INTERVAL_SECONDS,
                connection_epoch=runtime.bridge.lifecycle.connection_epoch,
            )
            while time.monotonic() - start < SOAK_SECONDS:
                if task.done():
                    try:
                        await task
                    except Exception as exc:
                        emit("RUNTIME_STOPPED_DURING_SOAK", exception_chain=exception_chain(exc))
                        raise
                    raise RuntimeError("runtime exited during publication-suppressed soak")
                if runtime.bridge.lifecycle.state != FeedState.LIVE_TRUSTED:
                    raise RuntimeError(
                        f"feed left LIVE_TRUSTED during soak: "
                        f"{runtime.bridge.lifecycle.state.value}"
                    )
                await asyncio.sleep(1)

            elapsed = time.monotonic() - start
            anti_entropy_successes = max(0, adapter.rest_successes - 2)
            rows = store.read_events("nobitex", symbol)
            result = {
                "symbol": symbol,
                "selected_24h_quote_turnover": selected_turnover,
                "elapsed_seconds": round(elapsed, 2),
                "state": runtime.bridge.lifecycle.state.value,
                "connection_epoch": runtime.bridge.lifecycle.connection_epoch,
                "stream_attempts": adapter.stream_attempts,
                "rest_calls": adapter.rest_calls,
                "rest_successes": adapter.rest_successes,
                "rest_failures": adapter.rest_failures,
                "anti_entropy_successes": anti_entropy_successes,
                "suppressed_publications": adapter.suppressed_publications,
                "forwarded_publications": 0,
                "persisted_events": len(rows),
                "runtime_task_alive": not task.done(),
            }
            emit("PUBLICATION_SUPPRESSED_SOAK_RESULT", **result)
            if elapsed < SOAK_SECONDS:
                raise RuntimeError("soak ended before the required duration")
            if runtime.bridge.lifecycle.state != FeedState.LIVE_TRUSTED:
                raise RuntimeError("feed did not remain LIVE_TRUSTED")
            if adapter.stream_attempts != 1:
                raise RuntimeError("WebSocket stream reconnected during the soak")
            if anti_entropy_successes < MIN_ANTI_ENTROPY_SUCCESSES:
                raise RuntimeError(
                    f"expected at least {MIN_ANTI_ENTROPY_SUCCESSES} successful "
                    f"anti-entropy checks, got {anti_entropy_successes}"
                )
            if adapter.rest_failures:
                raise RuntimeError(
                    f"REST snapshot transport failures occurred: {adapter.rest_failures}"
                )
            if not rows:
                raise RuntimeError("no canonical baseline event was persisted")
            if task.done():
                raise RuntimeError("runtime task is not alive at soak completion")
            return 0
        finally:
            if not task.done():
                task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):
                pass
            store.close()


def main():
    emit(
        "NOBITEX_PUBLICATION_SUPPRESSED_SOAK_START",
        venue="nobitex",
        symbol="AUTO_LOWEST_24H_IRT_TURNOVER",
        mode="public_read_only",
        duration_seconds=SOAK_SECONDS,
        preflight_stability_seconds=STABILITY_PREFLIGHT_SECONDS,
        anti_entropy_interval_seconds=ANTI_ENTROPY_INTERVAL_SECONDS,
        min_anti_entropy_successes=MIN_ANTI_ENTROPY_SUCCESSES,
        note="WS publications are intentionally suppressed locally; this is not an exchange-quietness claim",
    )
    try:
        code = asyncio.run(run_soak())
    except Exception as exc:
        emit(
            "NOBITEX_PUBLICATION_SUPPRESSED_SOAK_FAILED",
            error=repr(exc),
            exception_chain=exception_chain(exc),
        )
        return 2
    emit("NOBITEX_PUBLICATION_SUPPRESSED_SOAK_EXIT", success=(code == 0), exit_code=code)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
