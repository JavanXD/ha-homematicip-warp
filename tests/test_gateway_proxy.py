"""Unit tests for the WARP CONNECT proxy security boundary."""

import base64
import unittest

from apps.warp_gateway.gateway_proxy import (
    is_allowed_target,
    is_authorized,
    parse_connect_target,
)


class GatewayProxyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.token = "0123456789abcdef0123456789abcdef"

    def test_accepts_homematic_cloud_hosts_and_ports(self) -> None:
        for host, port in (
            ("lookup.homematic.com", 48335),
            ("srv5001.a.homematic.com", 6969),
            ("srv5001.a.homematic.com", 8888),
            ("api.homematic-ip.com", 443),
        ):
            with self.subTest(host=host, port=port):
                self.assertTrue(is_allowed_target(host, port))

    def test_accepts_only_cloudflare_trace_as_non_homematic_host(self) -> None:
        self.assertTrue(is_allowed_target("www.cloudflare.com", 443))
        self.assertFalse(is_allowed_target("example.com", 443))
        self.assertFalse(is_allowed_target("www.cloudflare.com", 6969))

    def test_rejects_suffix_confusion_and_ip_literals(self) -> None:
        self.assertFalse(is_allowed_target("not-homematic.com.evil.test", 443))
        self.assertFalse(is_allowed_target("evilhomematic.com", 443))
        self.assertFalse(is_allowed_target("127.0.0.1", 443))
        self.assertFalse(is_allowed_target("192.168.1.1", 443))

    def test_rejects_unneeded_ports(self) -> None:
        self.assertFalse(is_allowed_target("lookup.homematic.com", 22))
        self.assertFalse(is_allowed_target("lookup.homematic.com", 80))

    def test_parse_connect_target(self) -> None:
        self.assertEqual(
            parse_connect_target("lookup.homematic.com:48335"),
            ("lookup.homematic.com", 48335),
        )
        self.assertIsNone(parse_connect_target("127.0.0.1:443"))
        self.assertIsNone(parse_connect_target("example.com:443"))
        self.assertIsNone(parse_connect_target("lookup.homematic.com"))
        self.assertIsNone(parse_connect_target("lookup.homematic.com:443/path"))
        self.assertIsNone(parse_connect_target("lookup.homematic.com:443?query"))
        self.assertIsNone(parse_connect_target("lookup.homematic.com:443#fragment"))
        self.assertIsNone(parse_connect_target("lookup.homematic.com:443\\\\path"))
        self.assertIsNone(parse_connect_target("user@lookup.homematic.com:443"))
        self.assertIsNone(parse_connect_target(" lookup.homematic.com:443"))

    def test_proxy_authorization(self) -> None:
        valid = base64.b64encode(f"warp:{self.token}".encode()).decode()
        self.assertTrue(is_authorized(f"Basic {valid}", self.token))
        self.assertFalse(is_authorized(f"Basic {valid}", "wrong-token"))
        self.assertFalse(is_authorized(None, self.token))
        self.assertFalse(is_authorized("Bearer " + valid, self.token))
        self.assertFalse(is_authorized("Basic not-base64", self.token))


if __name__ == "__main__":
    unittest.main()
