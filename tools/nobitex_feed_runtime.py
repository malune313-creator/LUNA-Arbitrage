"""Bounded read-only Nobitex runtime connecting transport to the trust bridge.

This runtime deliberately stops after a configured number of reconnect attempts.
A higher-level supervisor may restart it under operator policy; it never places
orders, uses credentials, or treats Centrifugo offsets as exchange sequences.
"""
import asyncio
import time

from tools.nobitex_feed_bridge import NobitexFeedBridge


class NobitexRuntimeError(RuntimeError):
    pass


class NobitexFeedRuntime:
    def __init__(
        self,
        adapter,
        store,
        symbol="BTCIRT",
        max_reconnects=3,
        base_backoff_seconds=0.5,
        max_backoff_seconds=8.0,
        publication_timeout_seconds=30.0,
        clock_ms=None,
        sleep=None,
    ):
        if isinstance(max_reconnects, bool) or not isinstance(max_reconnects, int) or max_reconnects < 0:
            raise ValueError("max_reconnects must be a non-negative integer")
        if base_backoff_seconds <= 0 or max_backoff_seconds < base_backoff_seconds:
            raise ValueError("invalid reconnect backoff bounds")
        if publication_timeout_seconds <= 0:
            raise ValueError("publication_timeout_seconds must be positive")
        self.adapter = adapter
        self.symbol = symbol.strip().upper()
        if not self.symbol:
            raise ValueError("symbol must be non-empty")
        self.bridge = NobitexFeedBridge(store, self.symbol)
        self.max_reconnects = max_reconnects
        self.base_backoff_seconds = float(base_backoff_seconds)
        self.max_backoff_seconds = float(max_backoff_seconds)
        self.publication_timeout_seconds = float(publication_timeout_seconds)
        self.clock_ms = clock_ms or (lambda: time.time_ns() // 1_000_000)
        self.sleep = sleep or asyncio.sleep
        self.reconnects_used = 0

    async def run(self):
        """Consume trusted books; reconnect with bounded exponential backoff.

        Returns only when the reconnect budget is exhausted or the adapter
        terminates unexpectedly after all allowed attempts.
        """
        last_error = None
        attempt = 0
        while attempt <= self.max_reconnects:
            iterator = None
            try:
                # Snapshot is obtained before opening the stream. The first full
                # WS publication is then reconciled against this REST baseline.
                snapshot = await asyncio.to_thread(
                    self.adapter.get_orderbook, self.symbol
                )
                iterator = self.adapter.stream_orderbook(self.symbol).__aiter__()
                first = await asyncio.wait_for(
                    anext(iterator), timeout=self.publication_timeout_seconds
                )
                self.bridge.on_transport_connected()
                result = self.bridge.bootstrap(snapshot, first, self.clock_ms())
                if not result["trusted"]:
                    raise NobitexRuntimeError("first WebSocket book failed trust pipeline")
                while True:
                    update = await asyncio.wait_for(
                        anext(iterator), timeout=self.publication_timeout_seconds
                    )
                    accepted = self.bridge.on_publication(update, self.clock_ms())
                    if not accepted:
                        raise NobitexRuntimeError("WebSocket update rejected by trust pipeline")
            except asyncio.CancelledError:
                self.bridge.on_transport_lost("runtime_cancelled")
                raise
            except StopAsyncIteration:
                last_error = NobitexRuntimeError("WebSocket stream ended unexpectedly")
            except Exception as exc:
                last_error = exc
            finally:
                close = locals().get("iterator")
                if close is not None:
                    aclose = getattr(close, "aclose", None)
                    if callable(aclose):
                        try:
                            await aclose()
                        except Exception:
                            pass
                self.bridge.on_transport_lost(
                    f"transport_or_pipeline_failure:{type(last_error).__name__ if last_error else 'unknown'}"
                )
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
