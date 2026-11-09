#!/usr/bin/env python3
"""Read-only live connectivity probe for Nobitex, executed on GitHub Actions."""
import asyncio
import json
import sys
import urllib.request
from datetime import datetime, timezone

from centrifuge import Client, ClientEventHandler, SubscriptionEventHandler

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
        headers={"Accept": "application/json", "User-Agent": "Nobitex-GitHub-Probe/1.0"},
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        payload = json.loads(response.read().decode("utf-8"))
        valid = (
            response.status == 200
            and isinstance(payload, dict)
            and isinstance(payload.get("bids"), list)
            and isinstance(payload.get("asks"), list)
        )
        emit("REST_ORDERBOOK", valid,
             status=response.status,
             bids_count=len(payload.get("bids", [])),
             asks_count=len(payload.get("asks", [])),
             last_update=payload.get("lastUpdate"))
        if not valid:
            raise RuntimeError("REST returned HTTP but no valid bids/asks arrays")
        return payload

class ClientEvents(ClientEventHandler):
    async def on_connected(self, ctx):
        emit("CENTRIFUGO_CONNECTED", True, context=str(ctx))
    async def on_disconnected(self, ctx):
        emit("CENTRIFUGO_DISCONNECTED", False, context=str(ctx))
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
        valid = (
            isinstance(data, dict)
            and isinstance(data.get("bids"), list)
            and isinstance(data.get("asks"), list)
        )
        emit("LIVE_ORDERBOOK_PUBLICATION", valid,
             bids_count=len(data.get("bids", [])) if isinstance(data, dict) else None,
             asks_count=len(data.get("asks", [])) if isinstance(data, dict) else None,
             last_update=data.get("lastUpdate") if isinstance(data, dict) else None,
             sample_bid=data.get("bids", [None])[0] if isinstance(data, dict) and data.get("bids") else None,
             sample_ask=data.get("asks", [None])[0] if isinstance(data, dict) and data.get("asks") else None)
        if valid:
            await self.queue.put(data)

async def test_websocket():
    queue = asyncio.Queue()
    client = Client(WS_URL, events=ClientEvents(), use_protobuf=False)
    sub = client.new_subscription(CHANNEL, events=SubEvents(queue))
    try:
        await client.connect()
        emit("WEBSOCKET_HANDSHAKE_AND_CONNECT", True, url=WS_URL)
        await sub.subscribe()
        emit("SUBSCRIBE_COMMAND_ACCEPTED", True, channel=CHANNEL)
        try:
            data = await asyncio.wait_for(queue.get(), timeout=PUBLICATION_TIMEOUT)
            emit("WEBSOCKET_LIVE_DATA", True,
                 bids_count=len(data["bids"]), asks_count=len(data["asks"]))
            return "LIVE_DATA_CONFIRMED"
        except asyncio.TimeoutError:
            emit("WEBSOCKET_LIVE_DATA", False,
                 reason=f"No order-book publication within {PUBLICATION_TIMEOUT}s; channel may only publish on book changes")
            return "CONNECTED_AND_SUBSCRIBED_NO_UPDATE"
    finally:
        await client.disconnect()

async def main():
    emit("PROBE_START", True, rest_url=REST_URL, websocket_url=WS_URL, channel=CHANNEL)
    try:
        test_rest()
    except Exception as exc:
        emit("REST_FAILED", False, error=repr(exc))
        return 2

    try:
        ws_result = await test_websocket()
    except Exception as exc:
        emit("WEBSOCKET_FAILED", False, error=repr(exc))
        return 3

    emit("PROBE_RESULT", ws_result == "LIVE_DATA_CONFIRMED", result=ws_result)
    return 0 if ws_result == "LIVE_DATA_CONFIRMED" else 4

if __name__ == "__main__":
    try:
        raise SystemExit(asyncio.run(main()))
    except KeyboardInterrupt:
        emit("PROBE_INTERRUPTED", False)
        raise SystemExit(130)
