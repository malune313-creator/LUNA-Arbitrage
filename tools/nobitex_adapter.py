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
from tools.nobitex_network import NobitexNetworkRoute


REST_BASE = "https://apiv2.nobitex.ir"
WEBSOCKET_URL = "wss://wss.nobitex.ir/connection/websocket"
DEFAULT_PUBLICATION_QUEUE_MAXSIZE = 1000


class QueueOverflowError(ConnectionError):
    """A full local publication queue invalidates stream continuity."""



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


def _report_error(errors, error):
    """Keep only the first fatal stream error; callbacks must never block."""
    try:
        errors.put_nowait(error)
    except asyncio.QueueFull:
        # The first unconsumed failure already invalidates this connection epoch.
        pass


class _ClientEvents(ClientEventHandler):
    """Surface SDK-managed reconnects so the outer runtime can re-bootstrap."""

    def __init__(self, errors):
        self.errors = errors
        self.connected_once = False

    async def on_connecting(self, ctx):
        # The first connecting event is normal setup. Any later one means the
        # SDK lost a previously established transport and is auto-reconnecting.
        if self.connected_once:
            _report_error(self.errors, ConnectionError(
                "Centrifugo transport entered automatic reconnect"
            ))

    async def on_connected(self, ctx):
        self.connected_once = True

    async def on_disconnected(self, ctx):
        _report_error(self.errors, ConnectionError(
            "Centrifugo transport disconnected"
        ))

    async def on_error(self, ctx):
        _report_error(self.errors, ConnectionError(f"Centrifugo client error: {ctx}"))


class _SubscriptionEvents(SubscriptionEventHandler):
    def __init__(self, symbol, queue, errors):
        self.symbol = symbol
        self.queue = queue
        self.errors = errors
        self.subscribed_once = False
        self.subscribed = asyncio.Event()

    async def on_subscribing(self, ctx):
        # Initial subscription is expected. A later subscribing transition is
        # an SDK-managed resubscribe and must force a fresh REST/WS bootstrap.
        if self.subscribed_once:
            _report_error(self.errors, ConnectionError(
                "Centrifugo subscription entered automatic resubscribe"
            ))

    async def on_subscribed(self, ctx):
        self.subscribed_once = True
        self.subscribed.set()

    async def on_unsubscribed(self, ctx):
        if self.subscribed_once:
            _report_error(self.errors, ConnectionError(
                "Centrifugo subscription was terminated"
            ))

    async def on_error(self, ctx):
        _report_error(self.errors, ConnectionError(f"Subscription error: {ctx}"))

    async def on_publication(self, ctx):
        payload = ctx.pub.data
        if isinstance(payload, str):
            try:
                payload = json.loads(payload)
            except json.JSONDecodeError as exc:
                _report_error(self.errors, ValueError(f"Invalid JSON publication: {exc}"))
                return
        try:
            update = normalize_order_book(
                payload,
                self.symbol,
                source="websocket",
                stream_offset=getattr(ctx.pub, "offset", None),
            )
            self.queue.put_nowait(update)
        except asyncio.QueueFull:
            # Never block an SDK callback and never silently drop a book.
            # Surface overflow as a retryable transport-integrity failure so
            # the runtime discards this epoch and obtains a fresh REST baseline.
            _report_error(self.errors, QueueOverflowError(
                "Nobitex publication queue overflow; snapshot resync required"
            ))
        except Exception as exc:
            _report_error(self.errors, exc)


class NobitexAdapter:
    """Public, read-only spot market-data adapter for Nobitex."""

    def __init__(
        self,
        timeout_seconds=20,
        queue_maxsize=DEFAULT_PUBLICATION_QUEUE_MAXSIZE,
        route=None,
    ):
        if isinstance(queue_maxsize, bool) or not isinstance(queue_maxsize, int) or queue_maxsize < 1:
            raise ValueError("queue_maxsize must be a positive integer")
        if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)) or timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        self.timeout_seconds = float(timeout_seconds)
        self.queue_maxsize = queue_maxsize
        self.route = route or NobitexNetworkRoute(mode="direct")
        if not isinstance(self.route, NobitexNetworkRoute):
            raise TypeError("route must be a NobitexNetworkRoute")
        self._rest_opener = self.route.build_rest_opener()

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
        with self._rest_opener.open(request, timeout=self.timeout_seconds) as response:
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
        queue = asyncio.Queue(maxsize=self.queue_maxsize)
        errors = asyncio.Queue(maxsize=1)
        client = Client(
            WEBSOCKET_URL,
            events=_ClientEvents(errors),
            use_protobuf=False,
            proxy=self.route.centrifuge_proxy,
        )
        subscription_events = _SubscriptionEvents(symbol, queue, errors)
        subscription = client.new_subscription(
            channel,
            events=subscription_events,
        )
        try:
            await client.connect()
            if on_state is not None:
                on_state("connected")
            if on_state is not None:
                on_state("subscribing")
            await subscription.subscribe()
            # The SDK's subscribe() only initiates the request; server
            # acknowledgement is delivered asynchronously via on_subscribed.
            await asyncio.wait_for(
                subscription_events.subscribed.wait(),
                timeout=self.timeout_seconds,
            )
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
                if pending:
                    await asyncio.gather(*pending, return_exceptions=True)
                if get_error in done:
                    raise get_error.result()
                yield get_update.result()
        finally:
            await client.disconnect()
