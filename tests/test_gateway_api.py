"""Tests for WARP gateway management status parsing."""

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


if __name__ == "__main__":
    unittest.main()
