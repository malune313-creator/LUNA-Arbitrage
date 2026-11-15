"""Read-only Nobitex public market-data adapter.

The adapter consumes full order-book publications. Fossil/delta mode is intentionally
not enabled; see Nobitex's public WebSocket documentation before changing this.
"""
import asyncio
import json
import urllib.request
from dataclasses import dataclass
from typing import AsyncIterator, Optional, Tuple

from centrifuge import Client, ClientEventHandler, SubscriptionEventHandler

from nobitex_orderbook_integrity import validate_order_book


REST_BASE = "https://apiv2.nobitex.ir"
WEBSOCKET_URL = "wss://ws.nobitex.ir/connection/websocket"


@dataclass(frozen=True)
class OrderBookUpdate:
    venue: str
    symbol: str
    timestamp_ms: int
    bids: Tuple[Tuple[str, str], ...]
    asks: Tuple[Tuple[str, str], ...]
    last_trade_price: Optional[str]
    source: str
    stream_offset: Optional[int] = None


def normalize_order_book(payload, symbol, source, stream_offset=None):
    summary = validate_order_book(payload)
    return OrderBookUpdate(
        venue="nobitex",
        symbol=symbol.upper(),
        timestamp_ms=summary["last_update"],
        bids=tuple((str(level[0]), str(level[1])) for level in payload["bids"]),
        asks=tuple((str(level[0]), str(level[1])) for level in payload["asks"]),
        last_trade_price=(
            str(payload["lastTradePrice"])
            if payload.get("lastTradePrice") is not None else None
        ),
        source=source,
        stream_offset=stream_offset if isinstance(stream_offset, int) else None,
    )


class _ClientEvents(ClientEventHandler):
    def __init__(self, errors):
        self.errors = errors

    async def on_error(self, ctx):
        await self.errors.put(ConnectionError(f"Centrifugo client error: {ctx}"))


class _SubscriptionEvents(SubscriptionEventHandler):
    def __init__(self, symbol, queue, errors):
        self.symbol = symbol
        self.queue = queue
        self.errors = errors

    async def on_error(self, ctx):
        await self.errors.put(ConnectionError(f"Subscription error: {ctx}"))

    async def on_publication(self, ctx):
        payload = ctx.pub.data
        if isinstance(payload, str):
            try:
                payload = json.loads(payload)
            except json.JSONDecodeError as exc:
                await self.errors.put(ValueError(f"Invalid JSON publication: {exc}"))
                return
        try:
            update = normalize_order_book(
                payload,
                self.symbol,
                source="websocket",
                stream_offset=getattr(ctx.pub, "offset", None),
            )
            await self.queue.put(update)
        except Exception as exc:
            await self.errors.put(exc)


class NobitexAdapter:
    """Public, read-only spot market-data adapter for Nobitex."""

    def __init__(self, timeout_seconds=20):
        self.timeout_seconds = timeout_seconds

    def get_orderbook(self, symbol="BTCIRT"):
        symbol = symbol.upper()
        url = f"{REST_BASE}/v3/orderbook/{symbol}"
        request = urllib.request.Request(
            url,
            headers={
                "Accept": "application/json",
                "User-Agent": "ReadOnly-Nobitex-Adapter/1.0",
            },
        )
        with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
            if response.status != 200:
                raise RuntimeError(f"Nobitex REST returned HTTP {response.status}")
            payload = json.loads(response.read().decode("utf-8"))
        return normalize_order_book(payload, symbol, source="rest")

    async def stream_orderbook(
        self, symbol="BTCIRT", on_state=None
    ) -> AsyncIterator[OrderBookUpdate]:
        """Yield validated full-book updates and report confirmed setup stages.

        on_state receives connected, subscribing, and subscribed only after the
        corresponding SDK operation has completed successfully.
        """
        symbol = symbol.upper()
        channel = f"public:orderbook-{symbol}"
        queue = asyncio.Queue()
        errors = asyncio.Queue()
        client = Client(
            WEBSOCKET_URL,
            events=_ClientEvents(errors),
            use_protobuf=False,
        )
        subscription = client.new_subscription(
            channel,
            events=_SubscriptionEvents(symbol, queue, errors),
        )
        try:
            await client.connect()
            if on_state is not None:
                on_state("connected")
            if on_state is not None:
                on_state("subscribing")
            await subscription.subscribe()
            if on_state is not None:
                on_state("subscribed")
            while True:
                get_update = asyncio.create_task(queue.get())
                get_error = asyncio.create_task(errors.get())
                done, pending = await asyncio.wait(
                    {get_update, get_error},
                    return_when=asyncio.FIRST_COMPLETED,
                )
                for task in pending:
                    task.cancel()
                if get_error in done:
                    raise get_error.result()
                yield get_update.result()
        finally:
            await client.disconnect()
