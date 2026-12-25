"""Tests for the integration-only Marketplace packaging step."""

from pathlib import Path
import json
from tempfile import TemporaryDirectory
import unittest

from scripts.package_integration import package_integration


ROOT = Path(__file__).resolve().parents[1]


class IntegrationPackageTests(unittest.TestCase):
    def test_builds_clean_hacs_repository_without_app_files(self):
        with TemporaryDirectory() as temporary:
            output = Path(temporary) / "integration-repository"
            package_integration(ROOT, output)

            manifest = json.loads(
                (
                    output
                    / "custom_components"
                    / "homematicip_cloud_warp"
                    / "manifest.json"
                ).read_text(encoding="utf-8")
            )
            self.assertEqual(manifest["domain"], "homematicip_cloud_warp")
            self.assertRegex(manifest["version"], r"^0\.1\.0-alpha1\+[0-9a-f]{12}$|^0\.1\.0-alpha1\+local$")
            self.assertEqual(
                manifest["documentation"],
                "https://github.com/JavanXD/homematicip-cloud-warp",
            )
            self.assertTrue((output / "hacs.json").is_file())
            self.assertTrue((output / "README.md").is_file())
            self.assertTrue((output / "CHANGELOG.md").is_file())
            self.assertTrue((output / ".github/workflows/ci.yml").is_file())
            self.assertEqual(
                (output / "requirements-ci.txt").read_text(encoding="utf-8"),
                (ROOT / "requirements-ci.txt").read_text(encoding="utf-8"),
            )
            self.assertTrue(
                (output / "tests/test_egress_throttle.py").is_file()
            )
            self.assertFalse((output / "apps").exists())
            self.assertFalse((output / "Dockerfile").exists())
            readme = (output / "README.md").read_text(encoding="utf-8")
            source_manifest = json.loads(
                (ROOT / "custom_components" / "homematicip_cloud_warp" / "manifest.json").read_text(
                    encoding="utf-8"
                )
            )
            expected_requirement = next(
                item for item in source_manifest["requirements"]
                if item.startswith("homematicip>=")
            )
            self.assertIn("WARP is disabled by default", readme)
            self.assertIn("there is no direct fallback", readme.lower())
            self.assertIn(expected_requirement, readme)


if __name__ == "__main__":
    unittest.main()
