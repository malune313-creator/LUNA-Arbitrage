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
PUBLICATION_TIMEOUT = 15
TARGET_PUBLICATIONS = 10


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
            await self.queue.put((data, getattr(ctx.pub, "offset", None)))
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
            first_data, first_offset = await asyncio.wait_for(queue.get(), timeout=PUBLICATION_TIMEOUT)
        except asyncio.TimeoutError:
            emit("WEBSOCKET_NO_PUBLICATION", False,
                 reason=f"No order-book change within {PUBLICATION_TIMEOUT}s")
            return False

        continuity = validate_snapshot_stream_continuity(rest_snapshot, first_data)
        emit("REST_WS_TIMESTAMP_CONTINUITY", True, **continuity)

        previous_timestamp = continuity["stream_last_update"]
        previous_offset = first_offset if isinstance(first_offset, int) else None
        publication_count = 1

        while publication_count < TARGET_PUBLICATIONS:
            try:
                data, offset = await asyncio.wait_for(queue.get(), timeout=PUBLICATION_TIMEOUT)
            except asyncio.TimeoutError:
                emit("STREAM_SOAK_INCOMPLETE", False,
                     received=publication_count, required=TARGET_PUBLICATIONS,
                     timeout_per_event_seconds=PUBLICATION_TIMEOUT)
                return False

            summary = validate_order_book(data)
            current_timestamp = summary["last_update"]
            if current_timestamp < previous_timestamp:
                raise RuntimeError(
                    f"lastUpdate regressed: {current_timestamp} < {previous_timestamp}"
                )

            if isinstance(offset, int) and previous_offset is not None and offset <= previous_offset:
                raise RuntimeError(f"Centrifugo publication offset did not increase: {offset} <= {previous_offset}")

            if isinstance(offset, int):
                previous_offset = offset
            previous_timestamp = current_timestamp
            publication_count += 1

        emit("STREAM_SEQUENCE_SOAK", True,
             publications_checked=publication_count,
             last_update=previous_timestamp,
             last_offset=previous_offset,
             timestamp_regressions=0,
             offset_regressions=0)
        return True
    finally:
        await client.disconnect()


async def main():
    emit("INTEGRITY_SOAK_START", True, symbol="BTCIRT", target_publications=TARGET_PUBLICATIONS)
    try:
        snapshot = test_rest()
    except Exception as exc:
        emit("REST_VALIDATION_FAILED", False, error=repr(exc))
        return 2

    try:
        ok = await test_websocket(snapshot)
    except Exception as exc:
        emit("WEBSOCKET_OR_SEQUENCE_FAILED", False, error=repr(exc))
        return 3

    emit("INTEGRITY_SOAK_RESULT", ok,
         result="REST_WS_AND_10_PUBLICATION_SEQUENCE_CONFIRMED" if ok else "STREAM_SOAK_INCOMPLETE")
    return 0 if ok else 4


if __name__ == "__main__":
    try:
        raise SystemExit(asyncio.run(main()))
    except KeyboardInterrupt:
        emit("PROBE_INTERRUPTED", False)
        raise SystemExit(130)
