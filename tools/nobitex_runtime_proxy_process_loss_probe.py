#!/usr/bin/env python3
"""Read-only live Nobitex recovery probe for local CONNECT proxy process loss.

The probe terminates the local proxy listener and all active tunnels after a
real first WebSocket publication, then restarts the listener on the same port.
TLS remains end-to-end to Nobitex. Only public market data is used.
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
RECOVERY_DEADLINE_SECONDS = 180
RESTART_DELAY_SECONDS = 0.2


def emit(stage, **fields):
    print(json.dumps({
        "time_utc": datetime.now(timezone.utc).isoformat(),
        "stage": stage,
        **fields,
    }, ensure_ascii=False, default=str), flush=True)


class RestartableConnectProxy:
    """Allow-listed local CONNECT proxy with a controlled process-loss event."""

    def __init__(self):
        self.server = None
        self.port = None
        self.active = {}
        self.accepted_tunnels = 0
        self.websocket_tunnels = 0
        self.process_losses = 0
        self.restarts = 0
        self.restart_task = None
        self._closed = False

    async def start(self):
        self.server = await asyncio.start_server(
            self._handle, "127.0.0.1", 0, reuse_address=True
        )
        self.port = self.server.sockets[0].getsockname()[1]
        return f"http://127.0.0.1:{self.port}"

    async def _listen_again(self):
        await asyncio.sleep(RESTART_DELAY_SECONDS)
        if self._closed:
            return
        try:
            self.server = await asyncio.start_server(
                self._handle, "127.0.0.1", self.port, reuse_address=True
            )
            self.restarts += 1
            emit("PROXY_PROCESS_RESTARTED", port=self.port, restart_count=self.restarts)
        except Exception as exc:
            emit("PROXY_PROCESS_RESTART_FAILED", port=self.port,
                 error=repr(exc), error_type=type(exc).__name__)
            raise

    async def simulate_process_loss(self):
        if self.process_losses:
            raise RuntimeError("proxy process loss may be injected only once")
        self.process_losses += 1
        emit("PROXY_PROCESS_LOSS_INJECTED",
             port=self.port, active_tunnels=len(self.active))
        server = self.server
        self.server = None
        if server is not None:
            server.close()
        # Abort active sockets before waiting for the server to finish closing;
        # active handlers must be released for wait_closed() to complete.
        for client_writer, upstream_writer in tuple(self.active.values()):
            client_writer.transport.abort()
            upstream_writer.transport.abort()
        self.active.clear()
        if server is not None:
            await server.wait_closed()
        emit("PROXY_LISTENER_STOPPED", port=self.port)
        self.restart_task = asyncio.create_task(self._listen_again())
        # Do not let the injected failure escape to the runtime until the
        # listener is demonstrably back on the same fixed endpoint. This keeps
        # the recovery assertion deterministic and avoids racing reconnects
        # against the test proxy's own restart operation.
        await asyncio.wait_for(self.restart_task, timeout=5)
        if self.server is None or self.restarts != 1:
            raise RuntimeError("proxy listener did not restart on its original port")

    async def _handle(self, client_reader, client_writer):
        upstream_writer = None
        tunnel_id = None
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
            done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in pending:
                task.cancel()
            if pending:
                await asyncio.gather(*pending, return_exceptions=True)
        except (asyncio.IncompleteReadError, ConnectionError, OSError, asyncio.TimeoutError) as exc:
            emit("TCP_PROXY_TUNNEL_ENDED", error=type(exc).__name__)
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

    async def wait_for_active_tunnel(self, tunnel_id, timeout=20):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if tunnel_id in self.active:
                return
            await asyncio.sleep(0.05)
        raise TimeoutError(f"TCP tunnel {tunnel_id} did not become active")

    async def close(self):
        self._closed = True
        if self.server is not None:
            self.server.close()
            await self.server.wait_closed()
            self.server = None
        if self.restart_task is not None and not self.restart_task.done():
            self.restart_task.cancel()
            await asyncio.gather(self.restart_task, return_exceptions=True)
        for client_writer, upstream_writer in tuple(self.active.values()):
            client_writer.close()
            upstream_writer.close()
        self.active.clear()


class LoseProxyAfterPublicationAdapter:
    def __init__(self, delegate, proxy):
        self.delegate = delegate
        self.proxy = proxy
        self.stream_attempts = 0
        self.runtime = None

    def get_orderbook(self, symbol):
        return self.delegate.get_orderbook(symbol)

    async def stream_orderbook(self, symbol, on_state=None):
        self.stream_attempts += 1
        attempt = self.stream_attempts
        emit("LIVE_STREAM_ATTEMPT", attempt=attempt, symbol=symbol)
        async for update in self.delegate.stream_orderbook(symbol, on_state=on_state):
            yield update
            if attempt == 1:
                # Do not inject the fault until this epoch has completed bootstrap
                # and the runtime has explicitly opened its trust gate.
                await self.proxy.wait_for_active_tunnel(1)
                deadline = time.monotonic() + 30
                while time.monotonic() < deadline:
                    lifecycle = self.runtime.bridge.lifecycle
                    if (lifecycle.state == FeedState.LIVE_TRUSTED
                            and lifecycle.connection_epoch == attempt):
                        break
                    await asyncio.sleep(0.05)
                else:
                    raise TimeoutError("runtime did not trust the first epoch before proxy-loss injection")
                await self.proxy.simulate_process_loss()


async def run_probe():
    proxy = RestartableConnectProxy()
    proxy_url = await proxy.start()
    # Explicit fixed-proxy route is shared by REST bootstrap and WSS.

    with tempfile.TemporaryDirectory(prefix="luna-nobitex-proxy-loss-") as tmp:
        store = SQLiteEventStore(f"{tmp}/events.sqlite3")
        adapter = LoseProxyAfterPublicationAdapter(
            NobitexAdapter(timeout_seconds=25, route=NobitexNetworkRoute(mode="fixed_proxy", proxy_url=proxy_url)), proxy
        )
        runtime = NobitexFeedRuntime(
            adapter=adapter,
            store=store,
            symbol=SYMBOL,
            max_reconnects=2,
            base_backoff_seconds=0.5,
            max_backoff_seconds=0.5,
            publication_timeout_seconds=12,
        )
        adapter.runtime = runtime
        runtime.bridge.pipeline.integrity = StreamIntegrityMonitor(max_future_skew_ms=180_000)
        task = asyncio.create_task(runtime.run(), name="nobitex-proxy-process-loss")
        deadline = time.monotonic() + RECOVERY_DEADLINE_SECONDS
        try:
            while time.monotonic() < deadline:
                lifecycle = runtime.bridge.lifecycle
                if (
                    proxy.process_losses == 1
                    and proxy.restarts == 1
                    and proxy.websocket_tunnels >= 2
                    and adapter.stream_attempts >= 2
                    and lifecycle.state == FeedState.LIVE_TRUSTED
                    and lifecycle.connection_epoch >= 2
                ):
                    rows = store.read_events("nobitex", SYMBOL)
                    emit(
                        "LIVE_RUNTIME_PROXY_PROCESS_LOSS_RECOVERED_TRUSTED",
                        connection_epoch=lifecycle.connection_epoch,
                        stream_attempts=adapter.stream_attempts,
                        reconnects_used=runtime.reconnects_used,
                        tcp_tunnels=proxy.websocket_tunnels,
                        process_losses=proxy.process_losses,
                        proxy_restarts=proxy.restarts,
                        persisted_events=len(rows),
                        state=lifecycle.state.value,
                    )
                    if len(rows) < 1:
                        raise RuntimeError("expected at least one canonical event after recovery")
                    return 0
                if proxy.restart_task is not None and proxy.restart_task.done():
                    try:
                        proxy.restart_task.result()
                    except Exception as exc:
                        emit("PROXY_RESTART_TASK_FAILED", error=repr(exc))
                        return 5
                if task.done():
                    try:
                        await task
                    except Exception as exc:
                        emit("RUNTIME_STOPPED_BEFORE_PROXY_RECOVERY", error=repr(exc))
                        return 3
                await asyncio.sleep(0.2)
            emit(
                "LIVE_RUNTIME_PROXY_PROCESS_LOSS_TIMEOUT",
                process_losses=proxy.process_losses,
                proxy_restarts=proxy.restarts,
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
        "LIVE_RUNTIME_PROXY_PROCESS_LOSS_START",
        venue="nobitex",
        symbol=SYMBOL,
        mode="public_read_only",
        fault="local CONNECT proxy listener and active tunnel process-loss simulation",
        tls_interception=False,
        max_reconnects=2,
    )
    try:
        code = asyncio.run(run_probe())
    except Exception as exc:
        emit("LIVE_RUNTIME_PROXY_PROCESS_LOSS_FAILED", error=repr(exc))
        return 2
    emit("LIVE_RUNTIME_PROXY_PROCESS_LOSS_RESULT",
         success=(code == 0), exit_code=code)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
