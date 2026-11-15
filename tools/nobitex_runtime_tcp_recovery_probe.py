#!/usr/bin/env python3
"""Read-only live Nobitex recovery probe with a one-shot TCP tunnel cut.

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
from tools.nobitex_adapter import NobitexAdapter
from tools.nobitex_feed_runtime import NobitexFeedRuntime

UPSTREAM_HOST = "ws.nobitex.ir"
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


class OneShotTcpCutProxy:
    """Minimal CONNECT tunnel proxy restricted to the Nobitex WS host."""

    def __init__(self):
        self.server = None
        self.active = set()
        self.cut_done = False
        self.accepted_tunnels = 0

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
            if target.lower() not in (f"{UPSTREAM_HOST}:{UPSTREAM_PORT}".lower(),):
                client_writer.write(b"HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n")
                await client_writer.drain()
                emit("PROXY_REJECTED_TARGET", target=target)
                return
            upstream_reader, upstream_writer = await asyncio.wait_for(
                asyncio.open_connection(UPSTREAM_HOST, UPSTREAM_PORT), 15
            )
            self.accepted_tunnels += 1
            pair = (client_writer, upstream_writer)
            self.active.add(pair)
            client_writer.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")
            await client_writer.drain()
            emit("TCP_CONNECT_TUNNEL_ESTABLISHED", tunnel=self.accepted_tunnels, target=target)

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
                self.active.discard((client_writer, upstream_writer))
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

    def cut_once(self):
        if self.cut_done:
            return False
        if not self.active:
            raise RuntimeError("no active TCP tunnel available for controlled cut")
        self.cut_done = True
        emit("REAL_TCP_TUNNEL_CUT", active_tunnels=len(self.active))
        for client_writer, upstream_writer in tuple(self.active):
            client_writer.close()
            upstream_writer.close()
        return True

    async def close(self):
        if self.server is not None:
            self.server.close()
            await self.server.wait_closed()
        for client_writer, upstream_writer in tuple(self.active):
            client_writer.close()
            upstream_writer.close()
        self.active.clear()


class CutAfterFirstPublicationAdapter:
    def __init__(self, delegate, proxy):
        self.delegate = delegate
        self.proxy = proxy
        self.stream_attempts = 0

    def get_orderbook(self, symbol):
        return self.delegate.get_orderbook(symbol)

    async def stream_orderbook(self, symbol, on_state=None):
        self.stream_attempts += 1
        attempt = self.stream_attempts
        emit("LIVE_STREAM_ATTEMPT", attempt=attempt, symbol=symbol)
        async for update in self.delegate.stream_orderbook(symbol, on_state=on_state):
            yield update
            if attempt == 1 and not self.proxy.cut_done:
                # The runtime has consumed and bootstrapped this real publication.
                await asyncio.sleep(0.05)
                if not self.proxy.cut_once():
                    raise RuntimeError("one-shot TCP cut was not performed")


async def run_probe():
    proxy = OneShotTcpCutProxy()
    proxy_url = await proxy.start()
    # centrifuge-python/websockets honors WSS_PROXY. NO_PROXY is cleared so
    # the WSS connection cannot silently bypass the controlled tunnel.
    os.environ["WSS_PROXY"] = proxy_url
    os.environ["NO_PROXY"] = ""
    os.environ["no_proxy"] = ""

    with tempfile.TemporaryDirectory(prefix="luna-nobitex-tcp-recovery-") as tmp:
        store = SQLiteEventStore(f"{tmp}/events.sqlite3")
        adapter = CutAfterFirstPublicationAdapter(
            NobitexAdapter(timeout_seconds=25), proxy
        )
        runtime = NobitexFeedRuntime(
            adapter=adapter,
            store=store,
            symbol=SYMBOL,
            max_reconnects=1,
            base_backoff_seconds=0.5,
            max_backoff_seconds=0.5,
            publication_timeout_seconds=PUBLICATION_TIMEOUT_SECONDS,
        )
        runtime.bridge.pipeline.integrity = StreamIntegrityMonitor(max_age_ms=180_000)
        task = asyncio.create_task(runtime.run(), name="nobitex-live-tcp-recovery")
        deadline = time.monotonic() + RECOVERY_DEADLINE_SECONDS
        try:
            while time.monotonic() < deadline:
                lifecycle = runtime.bridge.lifecycle
                if (
                    proxy.cut_done
                    and proxy.accepted_tunnels >= 2
                    and adapter.stream_attempts >= 2
                    and lifecycle.state == FeedState.LIVE_TRUSTED
                    and lifecycle.connection_epoch == 2
                ):
                    rows = store.read_events("nobitex", SYMBOL)
                    emit(
                        "LIVE_RUNTIME_TCP_RECOVERED_TRUSTED",
                        connection_epoch=lifecycle.connection_epoch,
                        stream_attempts=adapter.stream_attempts,
                        reconnects_used=runtime.reconnects_used,
                        tcp_tunnels=proxy.accepted_tunnels,
                        persisted_events=len(rows),
                        state=lifecycle.state.value,
                    )
                    if len(rows) < 2:
                        raise RuntimeError("expected canonical events from both connection epochs")
                    return 0
                if task.done():
                    try:
                        await task
                    except Exception as exc:
                        emit("RUNTIME_STOPPED_BEFORE_TCP_RECOVERY", error=repr(exc))
                        return 3
                await asyncio.sleep(0.2)
            emit(
                "LIVE_RUNTIME_TCP_RECOVERY_TIMEOUT",
                cut_done=proxy.cut_done,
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
        fault="one local CONNECT tunnel TCP close after first real publication",
        tls_interception=False,
        max_reconnects=1,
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
