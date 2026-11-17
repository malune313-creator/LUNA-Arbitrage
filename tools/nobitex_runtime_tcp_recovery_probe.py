#!/usr/bin/env python3
"""Read-only live Nobitex recovery probe with a repeated TCP tunnel cuts.

A local allow-listed HTTP CONNECT proxy tunnels TLS end-to-end to Nobitex. After
the first real WebSocket book is delivered to the runtime, the probe closes the
TCP tunnel once. The SDK/runtime must detect loss and bootstrap a fresh session.
No TLS interception, credentials, private APIs, or trading operations are used.
"""
import asyncio
import json
import os
import tempfile
import time
from datetime import datetime, timezone

from core_market_data.feed_lifecycle import FeedState
from core_market_data.integrity import StreamIntegrityMonitor
from core_market_data.storage import SQLiteEventStore
from tools.nobitex_network import NobitexNetworkRoute
from tools.nobitex_adapter import NobitexAdapter
from tools.nobitex_feed_runtime import NobitexFeedRuntime

UPSTREAM_HOST = "ws.nobitex.ir"
REST_HOST = "apiv2.nobitex.ir"
UPSTREAM_PORT = 443
SYMBOL = "BTCIRT"
PUBLICATION_TIMEOUT_SECONDS = 90
RECOVERY_DEADLINE_SECONDS = 180


def emit(stage, **fields):
    print(json.dumps({
        "time_utc": datetime.now(timezone.utc).isoformat(),
        "stage": stage,
        **fields,
    }, ensure_ascii=False, default=str), flush=True)


class RepeatedTcpCutProxy:
    """Minimal CONNECT tunnel proxy restricted to the Nobitex WS host."""

    def __init__(self):
        self.server = None
        self.active = {}
        self.cut_tunnels = set()
        self.accepted_tunnels = 0
        self.websocket_tunnels = 0

    async def start(self):
        self.server = await asyncio.start_server(self._handle, "127.0.0.1", 0)
        port = self.server.sockets[0].getsockname()[1]
        return f"http://127.0.0.1:{port}"

    async def _handle(self, client_reader, client_writer):
        upstream_writer = None
        try:
            header = await asyncio.wait_for(client_reader.readuntil(b"\r\n\r\n"), 10)
            request_line = header.split(b"\r\n", 1)[0].decode("ascii", "replace")
            parts = request_line.split()
            if len(parts) != 3 or parts[0].upper() != "CONNECT":
                client_writer.write(b"HTTP/1.1 405 Method Not Allowed\r\nConnection: close\r\n\r\n")
                await client_writer.drain()
                return
            target = parts[1]
            try:
                upstream_host, upstream_port_text = target.rsplit(":", 1)
                upstream_port = int(upstream_port_text)
            except (ValueError, TypeError):
                upstream_host, upstream_port = "", 0
            if (upstream_host.lower() not in {UPSTREAM_HOST.lower(), REST_HOST.lower()}
                    or upstream_port != UPSTREAM_PORT):
                client_writer.write(b"HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n")
                await client_writer.drain()
                emit("PROXY_REJECTED_TARGET", target=target)
                return
            is_websocket = upstream_host.lower() == UPSTREAM_HOST.lower()
            upstream_reader, upstream_writer = await asyncio.wait_for(
                asyncio.open_connection(upstream_host, upstream_port), 15
            )
            self.accepted_tunnels += 1
            if is_websocket:
                self.websocket_tunnels += 1
                tunnel_id = self.websocket_tunnels
            else:
                tunnel_id = -self.accepted_tunnels
            pair = (client_writer, upstream_writer)
            self.active[tunnel_id] = pair
            client_writer.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")
            await client_writer.drain()
            emit("TCP_CONNECT_TUNNEL_ESTABLISHED", tunnel=tunnel_id, target=target)

            async def pump(reader, writer):
                while True:
                    data = await reader.read(65536)
                    if not data:
                        break
                    writer.write(data)
                    await writer.drain()

            tasks = {
                asyncio.create_task(pump(client_reader, upstream_writer)),
                asyncio.create_task(pump(upstream_reader, client_writer)),
            }
            done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in pending:
                task.cancel()
            if pending:
                await asyncio.gather(*pending, return_exceptions=True)
        except (asyncio.IncompleteReadError, ConnectionError, OSError, asyncio.TimeoutError) as exc:
            emit("TCP_PROXY_TUNNEL_ENDED", error=type(exc).__name__)
        finally:
            if upstream_writer is not None:
                self.active.pop(tunnel_id, None)
                upstream_writer.close()
                try:
                    await upstream_writer.wait_closed()
                except Exception:
                    pass
            client_writer.close()
            try:
                await client_writer.wait_closed()
            except Exception:
                pass

    async def wait_for_active_tunnel(self, tunnel_id, timeout=15):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if tunnel_id in self.active:
                return
            await asyncio.sleep(0.05)
        raise TimeoutError(f"TCP tunnel {tunnel_id} did not become active")

    def cut_tunnel(self, tunnel_id):
        if tunnel_id in self.cut_tunnels:
            raise RuntimeError(f"TCP tunnel {tunnel_id} was already cut")
        pair = self.active.get(tunnel_id)
        if pair is None:
            raise RuntimeError(f"TCP tunnel {tunnel_id} is not active")
        self.cut_tunnels.add(tunnel_id)
        emit("REAL_TCP_TUNNEL_CUT", tunnel=tunnel_id, cut_count=len(self.cut_tunnels))
        client_writer, upstream_writer = pair
        client_writer.close()
        upstream_writer.close()
        return True

    async def close(self):
        if self.server is not None:
            self.server.close()
            await self.server.wait_closed()
        for client_writer, upstream_writer in tuple(self.active.values()):
            client_writer.close()
            upstream_writer.close()
        self.active.clear()


class CutAfterFirstPublicationAdapter:
    def __init__(self, delegate, proxy, cut_cycles):
        self.delegate = delegate
        self.proxy = proxy
        self.cut_cycles = cut_cycles
        self.stream_attempts = 0
        self.runtime = None

    def get_orderbook(self, symbol):
        return self.delegate.get_orderbook(symbol)

    async def _cut_after_trusted_epoch(self, attempt):
        # The cut runs independently of subsequent market publications. This
        # prevents quiet markets from delaying or suppressing fault injection.
        await self.proxy.wait_for_active_tunnel(attempt)
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            lifecycle = self.runtime.bridge.lifecycle
            if (lifecycle.state == FeedState.LIVE_TRUSTED
                    and lifecycle.connection_epoch == attempt):
                self.proxy.cut_tunnel(attempt)
                return
            await asyncio.sleep(0.05)
        raise TimeoutError(
            f"runtime did not trust connection epoch {attempt} before TCP cut"
        )

    async def stream_orderbook(self, symbol, on_state=None):
        self.stream_attempts += 1
        attempt = self.stream_attempts
        emit("LIVE_STREAM_ATTEMPT", attempt=attempt, symbol=symbol)
        cut_task = None
        try:
            async for update in self.delegate.stream_orderbook(symbol, on_state=on_state):
                if attempt <= self.cut_cycles and cut_task is None:
                    # Schedule before yielding so the runtime can process this
                    # publication and open LIVE_TRUSTED while the cut task waits.
                    cut_task = asyncio.create_task(
                        self._cut_after_trusted_epoch(attempt),
                        name=f"nobitex-tcp-cut-epoch-{attempt}",
                    )
                yield update
        finally:
            if cut_task is not None:
                if not cut_task.done():
                    cut_task.cancel()
                await asyncio.gather(cut_task, return_exceptions=True)


async def run_probe():
    cut_cycles = 3
    proxy = RepeatedTcpCutProxy()
    proxy_url = await proxy.start()
    # Explicit fixed-proxy route is shared by REST bootstrap and WSS.

    with tempfile.TemporaryDirectory(prefix="luna-nobitex-tcp-recovery-") as tmp:
        store = SQLiteEventStore(f"{tmp}/events.sqlite3")
        adapter = CutAfterFirstPublicationAdapter(
            NobitexAdapter(timeout_seconds=25, route=NobitexNetworkRoute(mode="fixed_proxy", proxy_url=proxy_url)), proxy, cut_cycles
        )
        runtime = NobitexFeedRuntime(
            adapter=adapter,
            store=store,
            symbol=SYMBOL,
            max_reconnects=cut_cycles,
            base_backoff_seconds=0.5,
            max_backoff_seconds=0.5,
            publication_timeout_seconds=PUBLICATION_TIMEOUT_SECONDS,
        )
        adapter.runtime = runtime
        runtime.bridge.pipeline.integrity = StreamIntegrityMonitor(max_future_skew_ms=180_000)
        task = asyncio.create_task(runtime.run(), name="nobitex-live-tcp-recovery")
        deadline = time.monotonic() + RECOVERY_DEADLINE_SECONDS
        try:
            while time.monotonic() < deadline:
                lifecycle = runtime.bridge.lifecycle
                if (
                    len(proxy.cut_tunnels) == cut_cycles
                    and proxy.websocket_tunnels >= cut_cycles + 1
                    and adapter.stream_attempts >= cut_cycles + 1
                    and lifecycle.state == FeedState.LIVE_TRUSTED
                    and lifecycle.connection_epoch == cut_cycles + 1
                ):
                    rows = store.read_events("nobitex", SYMBOL)
                    persisted_epochs = sorted({
                        row["payload"].get("connection_epoch") for row in rows
                    })
                    emit(
                        "LIVE_RUNTIME_TCP_RECOVERED_TRUSTED",
                        connection_epoch=lifecycle.connection_epoch,
                        stream_attempts=adapter.stream_attempts,
                        reconnects_used=runtime.reconnects_used,
                        tcp_tunnels=proxy.websocket_tunnels,
                        tcp_cuts=len(proxy.cut_tunnels),
                        persisted_events=len(rows),
                        persisted_connection_epochs=persisted_epochs,
                        state=lifecycle.state.value,
                    )
                    # Each of the three tunnels is cut only after its epoch is
                    # LIVE_TRUSTED; each trusted epoch may therefore persist its
                    # own canonical baseline. The final epoch must also be present.
                    expected_epochs = list(range(1, cut_cycles + 2))
                    if persisted_epochs != expected_epochs:
                        raise RuntimeError(
                            f"expected trusted persisted epochs {expected_epochs}, got {persisted_epochs}"
                        )
                    return 0
                if task.done():
                    try:
                        await task
                    except Exception as exc:
                        cause = exc.__cause__ or exc.__context__
                        emit(
                            "RUNTIME_STOPPED_BEFORE_TCP_RECOVERY",
                            error=repr(exc),
                            cause=repr(cause) if cause is not None else None,
                            cause_type=type(cause).__name__ if cause is not None else None,
                        )
                        return 3
                await asyncio.sleep(0.2)
            emit(
                "LIVE_RUNTIME_TCP_RECOVERY_TIMEOUT",
                tcp_cuts=len(proxy.cut_tunnels),
                tcp_tunnels=proxy.accepted_tunnels,
                stream_attempts=adapter.stream_attempts,
                state=runtime.bridge.lifecycle.state.value,
                connection_epoch=runtime.bridge.lifecycle.connection_epoch,
            )
            return 4
        finally:
            if not task.done():
                task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):
                pass
            await proxy.close()
            store.close()


def main():
    emit(
        "LIVE_RUNTIME_TCP_RECOVERY_START",
        venue="nobitex",
        symbol=SYMBOL,
        mode="public_read_only",
        fault="three consecutive local CONNECT tunnel TCP closes after real publications",
        tls_interception=False,
        max_reconnects=3,
    )
    try:
        code = asyncio.run(run_probe())
    except Exception as exc:
        emit("LIVE_RUNTIME_TCP_RECOVERY_FAILED", error=repr(exc))
        return 2
    emit("LIVE_RUNTIME_TCP_RECOVERY_RESULT", success=(code == 0), exit_code=code)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
