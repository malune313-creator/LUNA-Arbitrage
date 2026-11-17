import asyncio
import unittest

from tools.nobitex_adapter import _ClientEvents, _SubscriptionEvents


class CentrifugeLifecycleHandlerTests(unittest.IsolatedAsyncioTestCase):
    async def test_initial_client_connect_is_not_reported_as_reconnect(self):
        errors = asyncio.Queue()
        handler = _ClientEvents(errors)

        await handler.on_connecting(None)
        await handler.on_connected(None)

        self.assertTrue(errors.empty())
        self.assertTrue(handler.connected_once)

    async def test_internal_client_reconnect_is_reported_to_outer_runtime(self):
        errors = asyncio.Queue()
        handler = _ClientEvents(errors)

        await handler.on_connecting(None)
        await handler.on_connected(None)
        await handler.on_connecting(None)

        error = await errors.get()
        self.assertIsInstance(error, ConnectionError)
        self.assertIn("automatic reconnect", str(error))

    async def test_error_signaling_is_bounded_and_preserves_first_failure(self):
        errors = asyncio.Queue(maxsize=1)
        handler = _ClientEvents(errors)
        await handler.on_error("first")
        await handler.on_error("second")
        self.assertEqual(errors.maxsize, 1)
        error = await errors.get()
        self.assertIn("first", str(error))
        self.assertTrue(errors.empty())

    async def test_terminal_client_disconnect_is_reported(self):
        errors = asyncio.Queue()
        handler = _ClientEvents(errors)

        await handler.on_disconnected(None)

        self.assertIsInstance(await errors.get(), ConnectionError)

    async def test_initial_subscription_is_not_reported_as_resubscribe(self):
        errors = asyncio.Queue()
        handler = _SubscriptionEvents("BTCIRT", asyncio.Queue(), errors)

        await handler.on_subscribing(None)
        await handler.on_subscribed(None)

        self.assertTrue(errors.empty())
        self.assertTrue(handler.subscribed_once)
        self.assertTrue(handler.subscribed.is_set())

    async def test_internal_subscription_resubscribe_is_reported(self):
        errors = asyncio.Queue()
        handler = _SubscriptionEvents("BTCIRT", asyncio.Queue(), errors)

        await handler.on_subscribing(None)
        await handler.on_subscribed(None)
        await handler.on_subscribing(None)

        self.assertTrue(handler.subscribed.is_set())
        error = await errors.get()
        self.assertIsInstance(error, ConnectionError)
        self.assertIn("automatic resubscribe", str(error))

    async def test_terminated_subscription_is_reported(self):
        errors = asyncio.Queue()
        handler = _SubscriptionEvents("BTCIRT", asyncio.Queue(), errors)

        await handler.on_subscribing(None)
        await handler.on_subscribed(None)
        await handler.on_unsubscribed(None)

        self.assertIsInstance(await errors.get(), ConnectionError)


if __name__ == "__main__":
    unittest.main()
