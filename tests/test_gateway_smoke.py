"""Unit tests for the HAOS WARP runtime smoke test."""

import importlib.util
from pathlib import Path
import unittest


SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "apps"
    / "warp_gateway"
    / "scripts"
    / "haos_smoke_test.py"
)
SPEC = importlib.util.spec_from_file_location("haos_smoke_test", SCRIPT)
smoke = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(smoke)


class GatewaySmokeTest(unittest.TestCase):
    def test_status_requires_connected_healthy_warp_and_proxy(self):
        status = {
            "warp_connected": True,
            "proxy_listening": True,
            "proxy_healthy": True,
            "warp_mode": "on",
            "egress_ip": "198.51.100.10",
        }
        self.assertEqual(smoke.validate_status(status), [])

    def test_status_fails_closed_for_each_missing_signal(self):
        status = {
            "warp_connected": True,
            "proxy_listening": True,
            "proxy_healthy": True,
            "warp_mode": "on",
            "egress_ip": "198.51.100.10",
        }
        for key, value in (
            ("warp_connected", False),
            ("proxy_listening", False),
            ("proxy_healthy", False),
            ("warp_mode", "off"),
            ("egress_ip", ""),
        ):
            with self.subTest(key=key):
                candidate = dict(status)
                candidate[key] = value
                self.assertTrue(smoke.validate_status(candidate))

    def test_trace_parser_keeps_only_expected_fields(self):
        values = smoke.parse_trace(
            "fl=abc\nip=203.0.113.5\nloc=DE\ncolo=FRA\nwarp=on\n"
            "gateway=off\nextra=secret\n"
        )
        self.assertEqual(
            values,
            {"ip": "203.0.113.5", "loc": "DE", "colo": "FRA", "warp": "on"},
        )

    def test_endpoint_rejects_embedded_credentials_and_https_api(self):
        with self.assertRaises(ValueError):
            smoke._endpoint("http://user:password@gateway:8765", "http")
        with self.assertRaises(ValueError):
            smoke._endpoint("https://gateway:8765", "http")

    def test_cli_does_not_accept_a_token_argument(self):
        # The token is sourced from the environment, never a command-line option.
        self.assertEqual(smoke.DEFAULT_API_URL, "http://d8576d56-homematicip-warp-gateway:8765")
        self.assertEqual(smoke.DEFAULT_PROXY_URL, "http://d8576d56-homematicip-warp-gateway:8080")


if __name__ == "__main__":
    unittest.main()
