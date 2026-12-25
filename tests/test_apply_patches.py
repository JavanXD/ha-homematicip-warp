"""Tests for applying project-owned upstream overlays."""

from pathlib import Path
import tempfile
import unittest

from scripts.apply_patches import apply_patches


class ApplyPatchesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.patch_dir = self.root / "patches"
        self.patch_dir.mkdir()
        (self.root / "config.txt").write_text("before\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def _create_source_overlay(self, upstream_commit="abc123", files=None):
        import json

        destination = self.root / "custom_components" / "homematicip_cloud_warp"
        destination.mkdir(parents=True)
        (destination / "upstream.json").write_text(
            '{"repository":"home-assistant/core","ref":"2026.12.3",'
            '"commit":"abc123"}\n',
            encoding="utf-8",
        )
        overlay_files = self.patch_dir / "files"
        overlay_files.mkdir()
        (overlay_files / "gateway.py").write_text(
            "gateway implementation\n", encoding="utf-8"
        )
        manifest = {
            "repository": "home-assistant/core",
            "upstream_ref": "2026.12.3",
            "upstream_commit": upstream_commit,
            "destination": "custom_components/homematicip_cloud_warp",
            "files": files or ["gateway.py"],
        }
        (self.patch_dir / "overlay.json").write_text(
            json.dumps(manifest), encoding="utf-8"
        )
        return destination


    def test_project_manifest_overlay_uses_hassfest_key_order(self) -> None:
        import json

        manifest_path = (
            Path(__file__).resolve().parents[1]
            / "patches"
            / "homeassistant-integration"
            / "files"
            / "manifest.json"
        )
        manifest = json.loads(
            manifest_path.read_text(encoding="utf-8"),
            object_pairs_hook=list,
        )
        keys = [key for key, _ in manifest]
        self.assertEqual(keys[:2], ["domain", "name"])
        self.assertEqual(keys[2:], sorted(keys[2:]))

    def test_homematic_runtime_dependency_matches_tested_ci_pin(self) -> None:
        import json

        root = Path(__file__).resolve().parents[1]
        expected = "homematicip>=2.23.1"
        for relative_path in (
            "custom_components/homematicip_cloud_warp/manifest.json",
            "patches/homeassistant-integration/files/manifest.json",
        ):
            manifest = json.loads((root / relative_path).read_text(encoding="utf-8"))
            self.assertIn(expected, manifest["requirements"])

        ci_requirements = (root / "requirements-ci.txt").read_text(encoding="utf-8")
        tested_pins = [
            line for line in ci_requirements.splitlines()
            if line.startswith("homematicip==")
        ]
        self.assertEqual(len(tested_pins), 1)
        tested_version = tuple(
            int(part) for part in tested_pins[0].partition("==")[2].split(".")
        )
        self.assertGreaterEqual(tested_version, (2, 23, 1))

    def test_repository_readme_documents_marketplace_app_limitation(self) -> None:
        readme = (Path(__file__).resolve().parents[1] / "README.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("Home Assistant 2026.11", readme)
        self.assertIn("Marketplace", readme)
        self.assertIn("refuses repositories that contain Home Assistant OS Apps", readme)
        self.assertNotIn("hacs_repository.svg", readme)

    def test_pinned_source_overlay_is_copied(self) -> None:
        destination = self._create_source_overlay()
        applied = apply_patches(self.root, self.patch_dir)
        self.assertEqual(
            (destination / "gateway.py").read_text(encoding="utf-8"),
            "gateway implementation\n",
        )
        self.assertEqual(len(applied), 2)

    def test_source_overlay_rejects_upstream_drift(self) -> None:
        destination = self._create_source_overlay(upstream_commit="other")
        with self.assertRaises(SystemExit):
            apply_patches(self.root, self.patch_dir)
        self.assertFalse((destination / "gateway.py").exists())

    def test_source_overlay_rejects_path_traversal(self) -> None:
        self._create_source_overlay(files=["../escape.py"])
        with self.assertRaises(SystemExit):
            apply_patches(self.root, self.patch_dir)
        self.assertFalse((self.root / "escape.py").exists())

    def test_patch_applies_after_check(self) -> None:
        (self.patch_dir / "0001-example.patch").write_text(
            "--- a/config.txt\n"
            "+++ b/config.txt\n"
            "@@ -1 +1 @@\n"
            "-before\n"
            "+after\n",
            encoding="utf-8",
        )

        applied = apply_patches(self.root, self.patch_dir)

        self.assertEqual(len(applied), 1)
        self.assertEqual(
            (self.root / "config.txt").read_text(encoding="utf-8"), "after\n"
        )

    def test_invalid_patch_does_not_modify_files(self) -> None:
        (self.patch_dir / "0001-invalid.patch").write_text(
            "--- a/config.txt\n"
            "+++ b/config.txt\n"
            "@@ -1 +1 @@\n"
            "-not-the-current-content\n"
            "+after\n",
            encoding="utf-8",
        )

        with self.assertRaises(Exception):
            apply_patches(self.root, self.patch_dir)

        self.assertEqual(
            (self.root / "config.txt").read_text(encoding="utf-8"), "before\n"
        )


if __name__ == "__main__":
    unittest.main()
