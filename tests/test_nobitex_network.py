import os
import unittest

from tools.nobitex_network import NobitexNetworkRoute
from tools.nobitex_adapter import NobitexAdapter


class NobitexNetworkRouteTests(unittest.TestCase):
    def test_direct_route_explicitly_disables_ambient_proxy(self):
        route = NobitexNetworkRoute(mode="direct")
        self.assertIsNone(route.centrifuge_proxy)
        opener = route.build_rest_opener()
        proxy_handlers = [h for h in opener.handlers if h.__class__.__name__ == "ProxyHandler"]
        # build_opener suppresses its environment-derived default ProxyHandler
        # when an explicit empty ProxyHandler is supplied; no proxy handler remains.
        self.assertEqual(proxy_handlers, [])

    def test_fixed_proxy_route_is_shared_by_rest_and_websocket(self):
        proxy = "http://proxy.example.test:3128"
        route = NobitexNetworkRoute(mode="fixed_proxy", proxy_url=proxy)
        adapter = NobitexAdapter(route=route)
        self.assertIs(adapter.route, route)
        self.assertEqual(route.centrifuge_proxy, proxy)
        proxy_handlers = [h for h in adapter._rest_opener.handlers if h.__class__.__name__ == "ProxyHandler"]
        self.assertEqual(len(proxy_handlers), 1)
        self.assertEqual(
            proxy_handlers[0].proxies,
            {"http": proxy, "https": proxy},
        )

    def test_direct_environment_factory_does_not_read_proxy_environment(self):
        route = NobitexNetworkRoute.from_environment(
            mode="direct",
            environ={"LUNA_NOBITEX_PROXY_URL": "http://ignored.example:8080"},
        )
        self.assertEqual(route.mode, "direct")
        self.assertIsNone(route.proxy_url)

    def test_fixed_proxy_requires_environment_value(self):
        with self.assertRaisesRegex(ValueError, "LUNA_NOBITEX_PROXY_URL"):
            NobitexNetworkRoute.from_environment(
                mode="fixed_proxy", environ={}
            )

    def test_proxy_url_validation(self):
        invalid = (
            "socks5://proxy.example:1080",
            "proxy.example:3128",
            "http://",
            "http://proxy.example:99999",
            "http://proxy.example:3128/path",
        )
        for value in invalid:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    NobitexNetworkRoute(mode="fixed_proxy", proxy_url=value)

    def test_proxy_credentials_are_not_exposed_by_repr(self):
        route = NobitexNetworkRoute(
            mode="fixed_proxy",
            proxy_url="http://user:secret@proxy.example:3128",
        )
        rendered = repr(route)
        self.assertNotIn("secret", rendered)
        self.assertNotIn("user:", rendered)
        self.assertIn("<redacted>", rendered)


if __name__ == "__main__":
    unittest.main()
