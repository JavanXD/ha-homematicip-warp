#!/usr/bin/env python3
"""Apply project-owned unified diffs after the upstream integration sync."""

from __future__ import annotations

import argparse
from pathlib import Path
import subprocess


def apply_patches(repo_root: Path, patch_dir: Path) -> list[Path]:
    """Check all overlays first, then apply them in deterministic order."""
    repo_root = repo_root.resolve()
    patch_dir = patch_dir.resolve()
    if not patch_dir.is_relative_to(repo_root):
        raise SystemExit("Patch directory must be inside the repository root.")

    patches = sorted(patch_dir.glob("*.patch"))
    if not patches:
        return []

    combined_patch = "\\n".join(
        patch.read_text(encoding="utf-8").rstrip() for patch in patches
    ) + "\\n"

    subprocess.run(
        ["git", "apply", "--check", "-"],
        input=combined_patch,
        text=True,
        cwd=repo_root,
        check=True,
    )
    subprocess.run(
        ["git", "apply", "-"],
        input=combined_patch,
        text=True,
        cwd=repo_root,
        check=True,
    )
    return patches


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument(
        "--patch-dir",
        type=Path,
        default=Path("patches/homeassistant-integration"),
    )
    args = parser.parse_args()
    patch_dir = args.patch_dir
    if not patch_dir.is_absolute():
        patch_dir = args.repo_root / patch_dir
    applied = apply_patches(args.repo_root, patch_dir)
    print(f"Applied {len(applied)} integration overlay patch(es).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
