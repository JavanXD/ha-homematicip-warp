#!/usr/bin/env python3
"""Apply reviewed Home Assistant integration patches and source overlays."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import subprocess


def _prepare_source_overlays(
    repo_root: Path, overlay_dir: Path
) -> tuple[Path | None, list[tuple[Path, Path]]]:
    """Validate the pinned upstream baseline and every source overlay first."""
    manifest_path = overlay_dir / "overlay.json"
    if not manifest_path.is_file():
        return None, []

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as err:
        raise SystemExit(f"Invalid integration overlay manifest: {err}") from err

    destination_rel = manifest.get("destination")
    if destination_rel != "custom_components/homematicip_cloud_warp":
        raise SystemExit("Unexpected integration overlay destination.")

    destination = repo_root / destination_rel
    upstream_path = destination / "upstream.json"
    if not upstream_path.is_file():
        raise SystemExit("Upstream metadata is missing; sync Core before applying overlays.")

    upstream = json.loads(upstream_path.read_text(encoding="utf-8"))
    if (
        upstream.get("repository") != manifest.get("repository")
        or upstream.get("ref") != manifest.get("upstream_ref")
        or upstream.get("commit") != manifest.get("upstream_commit")
    ):
        raise SystemExit(
            "The pinned upstream commit changed. Review and update the integration overlays."
        )

    files = manifest.get("files")
    if not isinstance(files, list) or not files:
        raise SystemExit("Integration overlay manifest has no files.")

    overlay_files = (overlay_dir / "files").resolve()
    prepared: list[tuple[Path, Path]] = []
    seen: set[str] = set()
    for item in files:
        if not isinstance(item, str) or not item:
            raise SystemExit("Invalid path in integration overlay manifest.")
        relative = Path(item)
        if relative.is_absolute() or ".." in relative.parts or item in seen:
            raise SystemExit(f"Unsafe or duplicate overlay path: {item}")
        seen.add(item)

        raw_source = overlay_files / relative
        if raw_source.is_symlink():
            raise SystemExit(f"Overlay source must not be a symlink: {item}")
        source = raw_source.resolve()
        target = (destination / relative).resolve()
        if not source.is_relative_to(overlay_files):
            raise SystemExit(f"Overlay source escapes its directory: {item}")
        if not target.is_relative_to(destination.resolve()):
            raise SystemExit(f"Overlay target escapes integration directory: {item}")
        if not source.is_file() or source.is_symlink():
            raise SystemExit(f"Missing or unsafe overlay source file: {item}")
        prepared.append((source, target))

    return manifest_path, prepared


def apply_patches(repo_root: Path, patch_dir: Path) -> list[Path]:
    """Check all overlays first, then apply them in deterministic order."""
    repo_root = repo_root.resolve()
    patch_dir = patch_dir.resolve()
    if not patch_dir.is_relative_to(repo_root):
        raise SystemExit("Patch directory must be inside the repository root.")

    patches = sorted(patch_dir.glob("*.patch"))
    combined_patch = ""
    if patches:
        combined_patch = "\n".join(
            patch.read_text(encoding="utf-8").rstrip() for patch in patches
        ) + "\n"
        subprocess.run(
            ["git", "apply", "--check", "-"],
            input=combined_patch,
            text=True,
            cwd=repo_root,
            check=True,
        )

    overlay_manifest, source_overlays = _prepare_source_overlays(
        repo_root, patch_dir
    )

    if patches:
        subprocess.run(
            ["git", "apply", "-"],
            input=combined_patch,
            text=True,
            cwd=repo_root,
            check=True,
        )

    for source, target in source_overlays:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)

    applied = list(patches)
    if overlay_manifest is not None:
        applied.extend([overlay_manifest, *(source for source, _ in source_overlays)])
    return applied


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
    print(f"Applied {len(applied)} integration overlay item(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
