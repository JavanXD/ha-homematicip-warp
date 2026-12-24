"""Tests for WARP gateway management status and reconnect handling."""

from pathlib import Path
from tempfile import TemporaryDirectory
import json
import threading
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

    def test_app_enrolls_with_mesh_connector_token(self):
        root = Path(__file__).resolve().parents[1]
        startup = (
            root / "apps" / "warp_gateway" / "rootfs" / "etc" / "s6-overlay"
            / "s6-rc.d" / "warp-gateway" / "run"
        ).read_text(encoding="utf-8")
        self.assertIn('connector new "$MESH_TOKEN"', startup)
        self.assertIn("mesh-connector-registered", startup)
        self.assertNotIn("registration new", startup)
        self.assertNotIn("mode warp+doh", startup)


class WarpFirewallTests(unittest.TestCase):
    def test_proxy_uid_has_no_private_network_bypass(self):
        root = Path(__file__).resolve().parents[1]
        script = (
            root / "apps" / "warp_gateway" / "rootfs" / "etc" / "s6-overlay"
            / "s6-rc.d" / "gateway-proxy" / "run"
        ).read_text(encoding="utf-8")
        self.assertIn("accept_count", script)
        self.assertIn("grep -c -- ' -j ACCEPT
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

    def test_persisted_reconnect_state_is_restored(self):
        with TemporaryDirectory() as directory:
            state_file = Path(directory) / "gateway-state.json"
            state_file.write_text(
                json.dumps(
                    {
                        "reconnect_count": 7,
                        "last_reconnect": "2026-12-24T10:00:00+00:00",
                        "last_reconnect_epoch": 1_000.0,
                    }
                ),
                encoding="utf-8",
            )
            gateway_api._STATE.clear()
            with patch.object(gateway_api, "STATE_FILE", state_file):
                gateway_api._load_state()
            self.assertEqual(gateway_api._STATE["reconnect_count"], 7)
            self.assertEqual(gateway_api._LAST_RECONNECT_AT, 1_000.0)

    @patch.object(gateway_api, "_save_state")
    @patch.object(gateway_api, "_warp_status", return_value=(True, "Connected"))
    @patch.object(
        gateway_api.subprocess,
        "run",
        return_value=SimpleNamespace(returncode=0, stdout="", stderr=""),
    )
    def test_concurrent_reconnect_requests_are_serialized(
        self, _run, _status, _save
    ):
        entered_probe = threading.Event()
        release_probe = threading.Event()
        probe_calls = 0

        def probe(_token, force=False):
            nonlocal probe_calls
            probe_calls += 1
            if probe_calls == 1:
                entered_probe.set()
                self.assertTrue(release_probe.wait(timeout=3))
                return {"egress_ip": "198.51.100.10"}
            return {"healthy": True, "egress_ip": "198.51.100.10"}

        results = []
        with patch.object(gateway_api, "_get_probe", side_effect=probe):
            first = threading.Thread(
                target=lambda: results.append(gateway_api._reconnect("test-token"))
            )
            second = threading.Thread(
                target=lambda: results.append(gateway_api._reconnect("test-token"))
            )
            first.start()
            self.assertTrue(entered_probe.wait(timeout=3))
            second.start()
            release_probe.set()
            first.join(timeout=3)
            second.join(timeout=3)

        self.assertFalse(first.is_alive())
        self.assertFalse(second.is_alive())
        self.assertEqual(sorted(status for status, _ in results), [200, 429])


if __name__ == "__main__":
    unittest.main()
", script)
        self.assertIn('if [[ "$accept_count" -ne 2 ]]; then', script)
        self.assertIn('"$tool" -A "$GATEWAY_CHAIN" -o lo -j ACCEPT', script)
        self.assertIn('"$tool" -A "$GATEWAY_CHAIN" -o "$WARP_INTERFACE" -j ACCEPT', script)
        self.assertIn('"$tool" -A "$GATEWAY_CHAIN" -j REJECT', script)
        for subnet in (
            "10.0.0.0/8",
            "172.16.0.0/12",
            "192.168.0.0/16",
            "100.64.0.0/10",
            "169.254.0.0/16",
            "fc00::/7",
            "fe80::/10",
        ):
            self.assertNotIn(f'-d "{subnet}" -j ACCEPT', script)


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

    def test_persisted_reconnect_state_is_restored(self):
        with TemporaryDirectory() as directory:
            state_file = Path(directory) / "gateway-state.json"
            state_file.write_text(
                json.dumps(
                    {
                        "reconnect_count": 7,
                        "last_reconnect": "2026-12-24T10:00:00+00:00",
                        "last_reconnect_epoch": 1_000.0,
                    }
                ),
                encoding="utf-8",
            )
            gateway_api._STATE.clear()
            with patch.object(gateway_api, "STATE_FILE", state_file):
                gateway_api._load_state()
            self.assertEqual(gateway_api._STATE["reconnect_count"], 7)
            self.assertEqual(gateway_api._LAST_RECONNECT_AT, 1_000.0)

    @patch.object(gateway_api, "_save_state")
    @patch.object(gateway_api, "_warp_status", return_value=(True, "Connected"))
    @patch.object(
        gateway_api.subprocess,
        "run",
        return_value=SimpleNamespace(returncode=0, stdout="", stderr=""),
    )
    def test_concurrent_reconnect_requests_are_serialized(
        self, _run, _status, _save
    ):
        entered_probe = threading.Event()
        release_probe = threading.Event()
        probe_calls = 0

        def probe(_token, force=False):
            nonlocal probe_calls
            probe_calls += 1
            if probe_calls == 1:
                entered_probe.set()
                self.assertTrue(release_probe.wait(timeout=3))
                return {"egress_ip": "198.51.100.10"}
            return {"healthy": True, "egress_ip": "198.51.100.10"}

        results = []
        with patch.object(gateway_api, "_get_probe", side_effect=probe):
            first = threading.Thread(
                target=lambda: results.append(gateway_api._reconnect("test-token"))
            )
            second = threading.Thread(
                target=lambda: results.append(gateway_api._reconnect("test-token"))
            )
            first.start()
            self.assertTrue(entered_probe.wait(timeout=3))
            second.start()
            release_probe.set()
            first.join(timeout=3)
            second.join(timeout=3)

        self.assertFalse(first.is_alive())
        self.assertFalse(second.is_alive())
        self.assertEqual(sorted(status for status, _ in results), [200, 429])


if __name__ == "__main__":
    unittest.main()
