"""Bounded read-only Nobitex runtime with quiet-market-safe bootstrap.

Order-book publication silence is not a transport timeout: Nobitex publishes only
when the book changes. Transport liveness is delegated to the Centrifuge SDK's
heartbeat and connection/subscription lifecycle callbacks.
"""
import asyncio
import time
from urllib.error import HTTPError

from tools.nobitex_adapter import QueueOverflowError
from tools.nobitex_anti_entropy import NobitexAntiEntropy
from tools.nobitex_feed_bridge import NobitexFeedBridge


class NobitexRuntimeError(RuntimeError):
    pass


def _is_retryable_error(error):
    """Retry transport/timeout failures; permanent schema/configuration errors fail closed."""
    if isinstance(error, HTTPError):
        return error.code in (408, 429) or 500 <= error.code <= 599
    return isinstance(
        error,
        (asyncio.TimeoutError, TimeoutError, ConnectionError, OSError, QueueOverflowError),
    )


class NobitexFeedRuntime:
    def __init__(
        self,
        adapter,
        store,
        symbol="BTCIRT",
        max_reconnects=3,
        base_backoff_seconds=0.5,
        max_backoff_seconds=8.0,
        subscription_timeout_seconds=20.0,
        publication_timeout_seconds=None,
        reader_queue_maxsize=1000,
        anti_entropy_interval_seconds=60.0,
        clock_ms=None,
        clock_monotonic_ns=None,
        sleep=None,
    ):
        if isinstance(max_reconnects, bool) or not isinstance(max_reconnects, int) or max_reconnects < 0:
            raise ValueError("max_reconnects must be a non-negative integer")
        if base_backoff_seconds <= 0 or max_backoff_seconds < base_backoff_seconds:
            raise ValueError("invalid reconnect backoff bounds")
        # Backward-compatible alias: this value now bounds subscription acknowledgement
        # only; it is never applied to order-book publication inactivity.
        if publication_timeout_seconds is not None:
            subscription_timeout_seconds = publication_timeout_seconds
        if subscription_timeout_seconds <= 0:
            raise ValueError("subscription_timeout_seconds must be positive")
        if isinstance(reader_queue_maxsize, bool) or not isinstance(reader_queue_maxsize, int) or reader_queue_maxsize < 1:
            raise ValueError("reader_queue_maxsize must be a positive integer")
        self.adapter = adapter
        self.symbol = symbol.strip().upper()
        if not self.symbol:
            raise ValueError("symbol must be non-empty")
        self.bridge = NobitexFeedBridge(store, self.symbol)
        self.max_reconnects = max_reconnects
        self.base_backoff_seconds = float(base_backoff_seconds)
        self.max_backoff_seconds = float(max_backoff_seconds)
        self.subscription_timeout_seconds = float(subscription_timeout_seconds)
        self.reader_queue_maxsize = reader_queue_maxsize
        if isinstance(anti_entropy_interval_seconds, bool) or not isinstance(anti_entropy_interval_seconds, (int, float)) or anti_entropy_interval_seconds <= 0:
            raise ValueError("anti_entropy_interval_seconds must be positive")
        self.anti_entropy_interval_seconds = float(anti_entropy_interval_seconds)
        self.clock_ms = clock_ms or (lambda: time.time_ns() // 1_000_000)
        self.clock_monotonic_ns = clock_monotonic_ns or time.monotonic_ns
        self.sleep = sleep or asyncio.sleep
        self.reconnects_used = 0

    async def _wait_for_subscription(self, subscribed, reader_done, reader_errors):
        subscribed_task = asyncio.create_task(subscribed.wait())
        reader_done_task = asyncio.create_task(reader_done.wait())
        done, pending = await asyncio.wait(
            {subscribed_task, reader_done_task},
            timeout=self.subscription_timeout_seconds,
            return_when=asyncio.FIRST_COMPLETED,
        )
        for task in pending:
            task.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
        if reader_errors:
            raise reader_errors[0]
        if subscribed.is_set():
            return
        if reader_done.is_set():
            raise ConnectionError("WebSocket stream ended before subscription acknowledgement")
        raise asyncio.TimeoutError("Nobitex subscription acknowledgement timed out")

    async def _next_publication(self, queue, reader_done, reader_errors, failure_event):
        # A transport error invalidates the entire epoch, including queued publications.
        if reader_errors:
            raise reader_errors[0]
        if not queue.empty():
            return queue.get_nowait()
        if reader_done.is_set():
            raise ConnectionError("Nobitex WebSocket stream ended unexpectedly")

        get_task = asyncio.create_task(queue.get())
        done_task = asyncio.create_task(reader_done.wait())
        failure_task = asyncio.create_task(failure_event.wait())
        done, pending = await asyncio.wait(
            {get_task, done_task, failure_task},
            return_when=asyncio.FIRST_COMPLETED,
        )
        for task in pending:
            task.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)

        if reader_errors:
            raise reader_errors[0]
        if failure_event.is_set():
            raise NobitexRuntimeError("Nobitex anti-entropy integrity failure")
        if not queue.empty():
            return queue.get_nowait()
        if reader_done.is_set():
            raise ConnectionError("Nobitex WebSocket stream ended unexpectedly")
        if get_task in done:
            return get_task.result()
        raise ConnectionError("Nobitex publication reader stopped")

    async def _run_attempt(self):
        # Nobitex recommends an initial REST snapshot before WebSocket subscription.
        snapshot_a = await asyncio.to_thread(
            self.adapter.get_orderbook, self.symbol
        )
        self.bridge.on_transport_starting()

        subscribed = asyncio.Event()
        reader_done = asyncio.Event()
        reader_errors = []
        failure_event = asyncio.Event()
        stop_anti_entropy = asyncio.Event()
        publications = asyncio.Queue(maxsize=self.reader_queue_maxsize)
        anti_entropy_task = None

        def on_state(state):
            self.bridge.on_transport_event(state)
            if state == "subscribed":
                subscribed.set()

        iterator = self.adapter.stream_orderbook(
            self.symbol, on_state=on_state
        ).__aiter__()

        async def reader():
            try:
                async for update in iterator:
                    try:
                        publications.put_nowait((
                            update,
                            self.clock_ms(),
                            self.clock_monotonic_ns(),
                        ))
                    except asyncio.QueueFull:
                        raise QueueOverflowError(
                            "runtime publication buffer overflow; snapshot resync required"
                        )
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                reader_errors.append(exc)
            finally:
                reader_done.set()

        reader_task = asyncio.create_task(reader(), name="nobitex-publication-reader")
        try:
            await self._wait_for_subscription(subscribed, reader_done, reader_errors)

            # The reader remains active while Snapshot B is fetched. Publications
            # arriving in this interval are buffered and reconciled after the baseline.
            snapshot_b = await asyncio.to_thread(
                self.adapter.get_orderbook, self.symbol
            )
            if reader_errors:
                raise reader_errors[0]
            if reader_done.is_set():
                raise ConnectionError("WebSocket stream ended during bootstrap")

            # Freeze the bootstrap buffer boundary. Publications already queued
            # are reconciled while the feed remains SYNCING; later arrivals are
            # processed by the LIVE_TRUSTED path and must be strictly newer.
            buffered_count = publications.qsize()
            buffered_updates = [
                publications.get_nowait() for _ in range(buffered_count)
            ]

            def pre_finalize_check():
                if reader_errors:
                    raise reader_errors[0]
                if reader_done.is_set():
                    raise ConnectionError(
                        "WebSocket stream ended during bootstrap reconciliation"
                    )

            self.bridge.bootstrap_snapshots(
                snapshot_a,
                snapshot_b,
                self.clock_ms(),
                self.clock_monotonic_ns(),
                buffered_publications=buffered_updates,
                pre_finalize_check=pre_finalize_check,
            )
            if reader_errors:
                raise reader_errors[0]

            checker = NobitexAntiEntropy(
                self.adapter,
                self.bridge,
                interval_seconds=self.anti_entropy_interval_seconds,
                clock_ms=self.clock_ms,
                clock_monotonic_ns=self.clock_monotonic_ns,
            )

            def on_anti_entropy_failure(error):
                reader_errors.append(error)
                failure_event.set()

            anti_entropy_task = asyncio.create_task(
                checker.run(
                    stop_anti_entropy,
                    on_anti_entropy_failure,
                    sleep=asyncio.sleep,
                ),
                name="nobitex-anti-entropy",
            )

            while True:
                update, received_ms, received_monotonic_ns = await self._next_publication(
                    publications, reader_done, reader_errors, failure_event
                )
                self.bridge.on_publication(
                    update, received_ms, received_monotonic_ns
                )
        finally:
            stop_anti_entropy.set()
            if anti_entropy_task is not None and not anti_entropy_task.done():
                anti_entropy_task.cancel()
                await asyncio.gather(anti_entropy_task, return_exceptions=True)
            if not reader_task.done():
                reader_task.cancel()
            await asyncio.gather(reader_task, return_exceptions=True)
            aclose = getattr(iterator, "aclose", None)
            if callable(aclose):
                try:
                    await aclose()
                except Exception:
                    pass

    async def run(self):
        """Run until retry exhaustion, a permanent failure, or operator cancellation."""
        last_error = None
        attempt = 0
        while attempt <= self.max_reconnects:
            last_error = None
            fatal_error = None
            try:
                await self._run_attempt()
            except asyncio.CancelledError:
                self.bridge.on_transport_lost("runtime_cancelled")
                raise
            except Exception as exc:
                last_error = exc
                if not _is_retryable_error(exc):
                    fatal_error = exc
            finally:
                self.bridge.on_transport_lost(
                    f"transport_or_pipeline_failure:{type(last_error).__name__ if last_error else 'unknown'}"
                )

            if fatal_error is not None:
                raise NobitexRuntimeError(
                    f"non-retryable Nobitex feed failure: {type(fatal_error).__name__}"
                ) from fatal_error
            if attempt >= self.max_reconnects:
                break
            delay = min(
                self.base_backoff_seconds * (2 ** attempt),
                self.max_backoff_seconds,
            )
            self.reconnects_used += 1
            await self.sleep(delay)
            attempt += 1
        raise NobitexRuntimeError(
            f"Nobitex feed stopped after {self.reconnects_used} reconnect attempts"
        ) from last_error
