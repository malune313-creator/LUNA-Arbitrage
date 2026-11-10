"""Public read-only Bitpin Centrifugo WebSocket transport.

Public channels only: market, orderbook, and matches. Payloads remain raw until
live fixtures establish their schema. This transport does not call ws-info and
does not use credentials or private/user channels.
"""
import asyncio
from dataclasses import dataclass
from typing import AsyncIterator, Optional


WEBSOCKET_URL = "wss://centrifugo.bitpin.org/connection/websocket"
PUBLIC_CHANNEL_PREFIXES = ("market:", "orderbook:", "matches:")


class BitpinWebSocketError(RuntimeError):
    pass


@dataclass(frozen=True)
class BitpinPublication:
    channel: str
    data: object
    offset: Optional[int] = None


def public_channel(kind, symbol):
    if kind not in ("market", "orderbook", "matches"):
        raise ValueError("kind must be market, orderbook, or matches")
    if not isinstance(symbol, str) or not symbol.strip():
        raise ValueError("symbol must be a non-empty string")
    return f"{kind}:{symbol.strip()}"


def validate_public_channel(channel):
    if not isinstance(channel, str) or not channel.strip():
        raise ValueError("channel must be a non-empty string")
    if not channel.startswith(PUBLIC_CHANNEL_PREFIXES):
        raise ValueError("only documented public market-data channels are allowed")
    if not channel.split(":", 1)[1].strip():
        raise ValueError("channel symbol must be non-empty")
    return channel


class BitpinWebSocketAdapter:
    """Async iterator over raw public Bitpin Centrifugo publications."""

    def __init__(self, queue_size=100):
        if isinstance(queue_size, bool) or not isinstance(queue_size, int) or queue_size <= 0:
            raise ValueError("queue_size must be a positive integer")
        self.queue_size = queue_size

    async def stream(self, channel) -> AsyncIterator[BitpinPublication]:
        channel = validate_public_channel(channel)
        # Import lazily so REST-only users and deterministic unit tests do not
        # need a WebSocket dependency merely to import the adapter package.
        try:
            from centrifuge import (
                Client, ClientEventHandler, SubscriptionEventHandler,
            )
        except ImportError as exc:
            raise BitpinWebSocketError(
                "WebSocket support requires the centrifuge-python package"
            ) from exc

        queue = asyncio.Queue(maxsize=self.queue_size)
        errors = asyncio.Queue(maxsize=1)

        class ClientEvents(ClientEventHandler):
            async def on_error(self, ctx):
                if errors.empty():
                    errors.put_nowait(BitpinWebSocketError(
                        f"Centrifugo client error: {ctx}"
                    ))

        class SubscriptionEvents(SubscriptionEventHandler):
            async def on_error(self, ctx):
                if errors.empty():
                    errors.put_nowait(BitpinWebSocketError(
                        f"Centrifugo subscription error: {ctx}"
                    ))

            async def on_publication(self, ctx):
                publication = ctx.pub
                item = BitpinPublication(
                    channel=channel,
                    data=publication.data,
                    offset=(
                        publication.offset
                        if isinstance(getattr(publication, "offset", None), int)
                        and not isinstance(publication.offset, bool)
                        else None
                    ),
                )
                try:
                    queue.put_nowait(item)
                except asyncio.QueueFull:
                    if errors.empty():
                        errors.put_nowait(BitpinWebSocketError(
                            "publication queue is full; refusing silent data loss"
                        ))

        client = Client(
            WEBSOCKET_URL,
            events=ClientEvents(),
            use_protobuf=False,
        )
        subscription = client.new_subscription(
            channel, events=SubscriptionEvents()
        )
        try:
            await client.connect()
            await subscription.subscribe()
            while True:
                get_item = asyncio.create_task(queue.get())
                get_error = asyncio.create_task(errors.get())
                done, pending = await asyncio.wait(
                    (get_item, get_error),
                    return_when=asyncio.FIRST_COMPLETED,
                )
                for task in pending:
                    task.cancel()
                if get_error in done:
                    raise get_error.result()
                yield get_item.result()
        finally:
            await client.disconnect()

    def stream_market(self, symbol):
        return self.stream(public_channel("market", symbol))

    def stream_orderbook(self, symbol):
        return self.stream(public_channel("orderbook", symbol))

    def stream_matches(self, symbol):
        return self.stream(public_channel("matches", symbol))
