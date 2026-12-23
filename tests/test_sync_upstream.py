"""Tests for the upstream integration synchronisation script."""

import json
from pathlib import Path
import tempfile
import unittest

from scripts.sync_upstream import DOMAIN, sync_integration


class SyncIntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.source = self.root / "upstream"
        self.destination = self.root / "custom_components" / DOMAIN
        self.core_root = self.root / "core"
        self.source.mkdir()
        self.core_root.mkdir()
        (self.source / "manifest.json").write_text(
            json.dumps({"domain": "homematicip_cloud", "name": "HomematicIP Cloud"}),
            encoding="utf-8",
        )
        (self.source / "const.py").write_text(
            'DOMAIN = "homematicip_cloud"\n', encoding="utf-8"
        )
        (self.source / "strings.json").write_text(
            '{"title": "HomematicIP Cloud"}', encoding="utf-8"
        )
        (self.core_root / "LICENSE").write_text("upstream license", encoding="utf-8")

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_sync_rewrites_domain_and_records_upstream(self) -> None:
        sync_integration(
            self.source,
            self.destination,
            "abcdef0123456789",
            "2026.12.3",
            self.core_root,
            self.root,
        )

        manifest = json.loads((self.destination / "manifest.json").read_text())
        metadata = json.loads((self.destination / "upstream.json").read_text())
        self.assertEqual(manifest["domain"], DOMAIN)
        self.assertEqual(manifest["version"], "0.1.0-dev.abcdef0")
        self.assertEqual(metadata["commit"], "abcdef0123456789")
        self.assertEqual(metadata["ref"], "2026.12.3")
        self.assertIn(DOMAIN, (self.destination / "const.py").read_text())
        self.assertIn(
            "HomematicIP Cloud WARP",
            (self.destination / "strings.json").read_text(),
        )
        self.assertTrue(
            (
                self.root
                / "LICENSES"
                / "Home-Assistant-Core-Apache-2.0.txt"
            ).is_file()
        )

    def test_unexpected_upstream_domain_preserves_existing_destination(self) -> None:
        self.destination.mkdir(parents=True)
        sentinel = self.destination / "keep.txt"
        sentinel.write_text("keep me", encoding="utf-8")
        (self.source / "manifest.json").write_text(
            json.dumps({"domain": "unexpected"}), encoding="utf-8"
        )

        with self.assertRaises(SystemExit):
            sync_integration(
                self.source,
                self.destination,
                "abcdef0",
                "2026.12.3",
                self.core_root,
                self.root,
            )

        self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep me")

    def test_unexpected_const_layout_preserves_existing_destination(self) -> None:
        self.destination.mkdir(parents=True)
        sentinel = self.destination / "keep.txt"
        sentinel.write_text("keep me", encoding="utf-8")
        (self.source / "const.py").write_text(
            'INTEGRATION_DOMAIN = "homematicip_cloud"\n', encoding="utf-8"
        )

        with self.assertRaises(SystemExit):
            sync_integration(
                self.source,
                self.destination,
                "abcdef0",
                "2026.12.3",
                self.core_root,
                self.root,
            )

        self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep me")

    def test_missing_required_upstream_file_preserves_existing_destination(self) -> None:
        self.destination.mkdir(parents=True)
        sentinel = self.destination / "keep.txt"
        sentinel.write_text("keep me", encoding="utf-8")
        (self.source / "const.py").unlink()

        with self.assertRaises(SystemExit):
            sync_integration(
                self.source,
                self.destination,
                "abcdef0",
                "2026.12.3",
                self.core_root,
                self.root,
            )

        self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep me")


if __name__ == "__main__":
    unittest.main()
