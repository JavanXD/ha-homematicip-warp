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
