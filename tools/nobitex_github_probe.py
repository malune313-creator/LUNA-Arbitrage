#!/usr/bin/env python3
"""Read-only live REST + WebSocket integrity probe for Nobitex."""
import asyncio
import json
import urllib.request
from datetime import datetime, timezone

from centrifuge import Client, ClientEventHandler, SubscriptionEventHandler
from nobitex_orderbook_integrity import (
    validate_order_book,
    validate_snapshot_stream_continuity,
)

REST_URL = "https://apiv2.nobitex.ir/v3/orderbook/BTCIRT"
WS_URL = "wss://ws.nobitex.ir/connection/websocket"
CHANNEL = "public:orderbook-BTCIRT"
PUBLICATION_TIMEOUT = 120


def emit(stage, ok, **data):
    print(json.dumps({
        "time_utc": datetime.now(timezone.utc).isoformat(),
        "stage": stage, "ok": bool(ok), **data
    }, ensure_ascii=False, default=str), flush=True)


def test_rest():
    request = urllib.request.Request(
        REST_URL,
        headers={"Accept": "application/json", "User-Agent": "Nobitex-GitHub-Probe/1.1"},
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        payload = json.loads(response.read().decode("utf-8"))
        if response.status != 200:
            raise RuntimeError(f"REST HTTP status {response.status}")
        summary = validate_order_book(payload)
        emit("REST_ORDERBOOK_VALIDATED", True, status=response.status, **summary)
        return payload


class ClientEvents(ClientEventHandler):
    async def on_connected(self, ctx):
        emit("CENTRIFUGO_CONNECTED", True, context=str(ctx))

    async def on_disconnected(self, ctx):
        emit("CENTRIFUGO_DISCONNECTED", True, context=str(ctx))

    async def on_error(self, ctx):
        emit("CENTRIFUGO_CLIENT_ERROR", False, context=str(ctx))


class SubEvents(SubscriptionEventHandler):
    def __init__(self, queue):
        self.queue = queue

    async def on_subscribed(self, ctx):
        emit("CHANNEL_SUBSCRIBED", True, context=str(ctx))

    async def on_error(self, ctx):
        emit("CHANNEL_SUBSCRIPTION_ERROR", False, context=str(ctx))

    async def on_publication(self, ctx):
        data = ctx.pub.data
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except json.JSONDecodeError:
                pass
        try:
            summary = validate_order_book(data)
            emit("LIVE_ORDERBOOK_VALIDATED", True, **summary)
            await self.queue.put(data)
        except Exception as exc:
            emit("LIVE_ORDERBOOK_INVALID", False, error=repr(exc))


async def test_websocket(rest_snapshot):
    queue = asyncio.Queue()
    client = Client(WS_URL, events=ClientEvents(), use_protobuf=False)
    sub = client.new_subscription(CHANNEL, events=SubEvents(queue))
    try:
        await client.connect()
        emit("WEBSOCKET_CONNECTED", True, url=WS_URL)
        await sub.subscribe()
        emit("SUBSCRIBE_REQUEST_SENT", True, channel=CHANNEL)
        try:
            publication = await asyncio.wait_for(queue.get(), timeout=PUBLICATION_TIMEOUT)
        except asyncio.TimeoutError:
            emit("WEBSOCKET_NO_PUBLICATION", False,
                 reason="No order-book change was published during the observation window")
            return False

        continuity = validate_snapshot_stream_continuity(rest_snapshot, publication)
        emit("REST_WS_TIMESTAMP_CONTINUITY", True, **continuity)
        return True
    finally:
        await client.disconnect()


async def main():
    emit("INTEGRITY_PROBE_START", True, symbol="BTCIRT", channel=CHANNEL)
    try:
        snapshot = test_rest()
    except Exception as exc:
        emit("REST_VALIDATION_FAILED", False, error=repr(exc))
        return 2

    try:
        ok = await test_websocket(snapshot)
    except Exception as exc:
        emit("WEBSOCKET_OR_CONTINUITY_FAILED", False, error=repr(exc))
        return 3

    emit("INTEGRITY_PROBE_RESULT", ok, result="REST_WS_TIMESTAMP_CONTINUITY_CONFIRMED" if ok else "NO_WS_PUBLICATION")
    return 0 if ok else 4


if __name__ == "__main__":
    try:
        raise SystemExit(asyncio.run(main()))
    except KeyboardInterrupt:
        emit("PROBE_INTERRUPTED", False)
        raise SystemExit(130)
