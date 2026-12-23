"""Tests for WARP gateway management status and reconnect handling."""

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from apps.warp_gateway import gateway_api


class WarpStatusTests(unittest.TestCase):
    @patch.object(gateway_api.subprocess, "run")
    def test_connected_status(self, run):
        run.return_value = SimpleNamespace(
            returncode=0, stdout="Status update: Connected", stderr=""
        )
        self.assertTrue(gateway_api._warp_status()[0])

    @patch.object(gateway_api.subprocess, "run")
    def test_disconnected_is_not_mistaken_for_connected(self, run):
        run.return_value = SimpleNamespace(
            returncode=0, stdout="Status update: Disconnected", stderr=""
        )
        self.assertFalse(gateway_api._warp_status()[0])

    @patch.object(gateway_api.subprocess, "run")
    def test_failed_cli_is_not_connected(self, run):
        run.return_value = SimpleNamespace(
            returncode=1, stdout="Connected", stderr=""
        )
        self.assertFalse(gateway_api._warp_status()[0])


class WarpManagementApiTests(unittest.TestCase):
    def setUp(self):
        self.old_state = dict(gateway_api._STATE)
        self.old_last_reconnect = gateway_api._LAST_RECONNECT_AT
        gateway_api._STATE.clear()
        gateway_api._STATE.update(
            {"reconnect_count": 0, "last_reconnect": None}
        )
        gateway_api._LAST_RECONNECT_AT = 0

    def tearDown(self):
        gateway_api._STATE.clear()
        gateway_api._STATE.update(self.old_state)
        gateway_api._LAST_RECONNECT_AT = self.old_last_reconnect

    def test_bearer_authentication(self):
        token = "a" * 64
        with TemporaryDirectory() as directory:
            token_file = Path(directory) / "api_token"
            token_file.write_text(token, encoding="utf-8")
            with patch.object(gateway_api, "TOKEN_FILE", token_file):
                handler = object.__new__(gateway_api.Handler)
                handler.headers = {"Authorization": f"Bearer {token}"}
                self.assertTrue(handler._authorized())
                handler.headers = {"Authorization": "Bearer wrong"}
                self.assertFalse(handler._authorized())
                handler.headers = {}
                self.assertFalse(handler._authorized())

    @patch.object(gateway_api, "_save_state")
    @patch.object(gateway_api, "_get_probe")
    @patch.object(gateway_api, "_warp_status", return_value=(True, "Connected"))
    @patch.object(
        gateway_api.subprocess,
        "run",
        return_value=SimpleNamespace(returncode=0, stdout="", stderr=""),
    )
    @patch.object(gateway_api.time, "time", side_effect=[1000.0, 1000.0, 1001.0])
    @patch.object(gateway_api.time, "monotonic", return_value=0.0)
    def test_reconnect_reports_ip_change_and_enforces_cooldown(
        self, _monotonic, _time, _run, _status, probe, _save
    ):
        probe.side_effect = [
            {"egress_ip": "198.51.100.10"},
            {"healthy": True, "egress_ip": "198.51.100.20"},
        ]
        status, result = gateway_api._reconnect("test-token")
        self.assertEqual(status, 200)
        self.assertTrue(result["ip_changed"])
        self.assertEqual(result["egress_ip"], "198.51.100.20")

        status, result = gateway_api._reconnect("test-token")
        self.assertEqual(status, 429)
        self.assertEqual(result["retry_after"], 300)


if __name__ == "__main__":
    unittest.main()
