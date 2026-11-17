#!/usr/bin/env python3
"""Read-only Nobitex recovery probe for a transient upstream DNS resolver failure.

The local allow-listed CONNECT proxy injects socket.gaierror(EAI_AGAIN) on its
first attempt to resolve ws.nobitex.ir, then uses the real system resolver on
subsequent attempts. TLS remains end-to-end. This tests the proxy's upstream
name-resolution failure boundary, NOT authoritative DNS outage or the host
runtime's own resolver path.
"""
import asyncio
import json
import os
import socket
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
RECOVERY_DEADLINE_SECONDS = 180


def emit(stage, **fields):
    print(json.dumps({
        "time_utc": datetime.now(timezone.utc).isoformat(),
        "stage": stage,
        **fields,
    }, ensure_ascii=False, default=str), flush=True)


class TransientDNSFailureProxy:
    """CONNECT proxy with one injected transient upstream resolver failure."""

    def __init__(self):
        self.server = None
        self.port = None
        self.connect_requests = 0
        self.injected_dns_failures = 0
        self.successful_tunnels = 0
        self.active = {}

    async def start(self):
        self.server = await asyncio.start_server(self._handle, "127.0.0.1", 0)
        self.port = self.server.sockets[0].getsockname()[1]
        return f"http://127.0.0.1:{self.port}"

    async def _handle(self, client_reader, client_writer):
        upstream_writer = None
        tunnel_id = None
        try:
            header = await asyncio.wait_for(
                client_reader.readuntil(b"\r\n\r\n"), 10
            )
            request_line = header.split(b"\r\n", 1)[0].decode("ascii", "replace")
            parts = request_line.split()
            if len(parts) != 3 or parts[0].upper() != "CONNECT":
                client_writer.write(
                    b"HTTP/1.1 405 Method Not Allowed\r\nConnection: close\r\n\r\n"
                )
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
                client_writer.write(
                    b"HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n"
                )
                await client_writer.drain()
                emit("PROXY_REJECTED_TARGET", target=target)
                return
            is_websocket = upstream_host.lower() == UPSTREAM_HOST.lower()

            if is_websocket:
                self.connect_requests += 1
            request_id = self.connect_requests
            if is_websocket and request_id == 1:
                self.injected_dns_failures += 1
                try:
                    raise socket.gaierror(socket.EAI_AGAIN, "injected temporary resolver failure")
                except socket.gaierror as exc:
                    emit(
                        "UPSTREAM_DNS_FAILURE_INJECTED",
                        request=request_id,
                        exception=type(exc).__name__,
                        errno=exc.errno,
                        host=UPSTREAM_HOST,
                        resolver_boundary="local CONNECT proxy upstream resolution",
                    )
                # Return a CONNECT failure equivalent to a transient resolver
                # failure; the client must abandon this stream attempt and retry.
                client_writer.write(
                    b"HTTP/1.1 502 Bad Gateway\r\n"
                    b"Connection: close\r\n\r\n"
                )
                await client_writer.drain()
                client_writer.close()
                return

            upstream_reader, upstream_writer = await asyncio.wait_for(
                asyncio.open_connection(upstream_host, upstream_port), 15
            )
            if is_websocket:
                self.successful_tunnels += 1
                tunnel_id = self.successful_tunnels
            else:
                tunnel_id = -1
            self.active[tunnel_id] = (client_writer, upstream_writer)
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
            _, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in pending:
                task.cancel()
            if pending:
                await asyncio.gather(*pending, return_exceptions=True)
        except (asyncio.IncompleteReadError, ConnectionError, OSError, asyncio.TimeoutError) as exc:
            emit("TCP_PROXY_TUNNEL_ENDED", error=type(exc).__name__, detail=str(exc))
        finally:
            if tunnel_id is not None:
                self.active.pop(tunnel_id, None)
            if upstream_writer is not None:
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

    async def close(self):
        if self.server is not None:
            self.server.close()
            await self.server.wait_closed()
            self.server = None
        for client_writer, upstream_writer in tuple(self.active.values()):
            client_writer.close()
            upstream_writer.close()
        self.active.clear()


class CountedAdapter:
    def __init__(self, delegate):
        self.delegate = delegate
        self.stream_attempts = 0

    def get_orderbook(self, symbol):
        return self.delegate.get_orderbook(symbol)

    async def stream_orderbook(self, symbol, on_state=None):
        self.stream_attempts += 1
        emit("LIVE_STREAM_ATTEMPT", attempt=self.stream_attempts, symbol=symbol)
        async for update in self.delegate.stream_orderbook(symbol, on_state=on_state):
            yield update


async def run_probe():
    proxy = TransientDNSFailureProxy()
    proxy_url = await proxy.start()
    # Explicit fixed-proxy route is shared by REST bootstrap and WSS.

    with tempfile.TemporaryDirectory(prefix="luna-nobitex-dns-recovery-") as tmp:
        store = SQLiteEventStore(f"{tmp}/events.sqlite3")
        adapter = CountedAdapter(NobitexAdapter(timeout_seconds=25, route=NobitexNetworkRoute(mode="fixed_proxy", proxy_url=proxy_url)))
        runtime = NobitexFeedRuntime(
            adapter=adapter,
            store=store,
            symbol=SYMBOL,
            max_reconnects=2,
            base_backoff_seconds=0.5,
            max_backoff_seconds=0.5,
            publication_timeout_seconds=12,
        )
        runtime.bridge.pipeline.integrity = StreamIntegrityMonitor(max_future_skew_ms=180_000)
        task = asyncio.create_task(runtime.run(), name="nobitex-dns-recovery")
        deadline = time.monotonic() + RECOVERY_DEADLINE_SECONDS
        try:
            while time.monotonic() < deadline:
                lifecycle = runtime.bridge.lifecycle
                if (
                    proxy.injected_dns_failures == 1
                    and proxy.successful_tunnels >= 1
                    and adapter.stream_attempts >= 2
                    and lifecycle.state == FeedState.LIVE_TRUSTED
                    and lifecycle.connection_epoch >= 2
                ):
                    rows = store.read_events("nobitex", SYMBOL)
                    emit(
                        "LIVE_RUNTIME_TRANSIENT_DNS_RECOVERED_TRUSTED",
                        connection_epoch=lifecycle.connection_epoch,
                        stream_attempts=adapter.stream_attempts,
                        reconnects_used=runtime.reconnects_used,
                        connect_requests=proxy.connect_requests,
                        injected_dns_failures=proxy.injected_dns_failures,
                        successful_tunnels=proxy.successful_tunnels,
                        persisted_events=len(rows),
                        state=lifecycle.state.value,
                    )
                    if len(rows) < 1:
                        raise RuntimeError("expected a persisted canonical event after DNS recovery")
                    return 0
                if task.done():
                    try:
                        await task
                    except Exception as exc:
                        emit("RUNTIME_STOPPED_BEFORE_DNS_RECOVERY", error=repr(exc))
                        return 3
                await asyncio.sleep(0.2)
            emit(
                "LIVE_RUNTIME_TRANSIENT_DNS_RECOVERY_TIMEOUT",
                injected_dns_failures=proxy.injected_dns_failures,
                successful_tunnels=proxy.successful_tunnels,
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
        "LIVE_RUNTIME_TRANSIENT_DNS_RECOVERY_START",
        venue="nobitex",
        symbol=SYMBOL,
        mode="public_read_only",
        fault="one injected EAI_AGAIN at local CONNECT proxy upstream resolver boundary",
        tls_interception=False,
        max_reconnects=2,
    )
    try:
        code = asyncio.run(run_probe())
    except Exception as exc:
        emit("LIVE_RUNTIME_TRANSIENT_DNS_RECOVERY_FAILED", error=repr(exc))
        return 2
    emit("LIVE_RUNTIME_TRANSIENT_DNS_RECOVERY_RESULT", success=(code == 0), exit_code=code)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
