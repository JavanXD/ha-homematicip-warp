#!/usr/bin/env python3
"""Synchronise the Homematic IP Cloud integration from Home Assistant Core."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile

DOMAIN = "homematicip_cloud_warp"
UPSTREAM_DOMAIN = "homematicip_cloud"


def sync_integration(
    source: Path, destination: Path, upstream_sha: str, upstream_ref: str, core_root: Path, repo_root: Path
) -> None:
    """Stage, validate, and atomically replace the mirrored integration."""
    source = source.resolve()
    destination = destination.resolve()
    core_root = core_root.resolve()
    repo_root = repo_root.resolve()

    manifest_source = source / "manifest.json"
    const_source = source / "const.py"
    if not manifest_source.is_file() or not const_source.is_file():
        raise SystemExit(f"Upstream integration not found or incomplete: {source}")

    manifest = json.loads(manifest_source.read_text(encoding="utf-8"))
    if manifest.get("domain") != UPSTREAM_DOMAIN:
        raise SystemExit(
            f"Unexpected upstream domain: {manifest.get('domain')!r}; "
            "review the sync script before proceeding."
        )

    const_text = const_source.read_text(encoding="utf-8")
    const_lines = const_text.splitlines()
    matching_lines = [
        index
        for index, line in enumerate(const_lines)
        if line == f'DOMAIN = "{UPSTREAM_DOMAIN}"'
    ]
    if len(matching_lines) != 1:
        raise SystemExit(
            "Could not safely identify exactly one DOMAIN assignment in upstream "
            "const.py. The upstream layout may have changed."
        )
    const_lines[matching_lines[0]] = f'DOMAIN = "{DOMAIN}"'
    rewritten_const = "\n".join(const_lines) + (
        "\n" if const_text.endswith("\n") else ""
    )

    destination.parent.mkdir(parents=True, exist_ok=True)
    backup = destination.with_name(f".{destination.name}.previous")

    with tempfile.TemporaryDirectory(
        prefix=f".{destination.name}.staging-", dir=destination.parent
    ) as temporary:
        staged = Path(temporary) / destination.name
        shutil.copytree(
            source,
            staged,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"),
        )

        manifest["domain"] = DOMAIN
        manifest["name"] = "HomematicIP Cloud WARP"
        manifest["version"] = f"0.1.0-dev.{upstream_sha[:7]}"
        (staged / "manifest.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

        (staged / "const.py").write_text(
            rewritten_const,
            encoding="utf-8",
        )

        strings_path = staged / "strings.json"
        if strings_path.exists():
            strings_text = strings_path.read_text(encoding="utf-8")
            strings_path.write_text(
                strings_text.replace("HomematicIP Cloud", "HomematicIP Cloud WARP"),
                encoding="utf-8",
            )

        metadata = {
            "repository": "home-assistant/core",
            "path": "homeassistant/components/homematicip_cloud",
            "ref": upstream_ref,
            "commit": upstream_sha,
            "custom_domain": DOMAIN,
        }
        (staged / "upstream.json").write_text(
            json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
        )

        # Validate staged output before touching the current destination.
        staged_manifest = json.loads(
            (staged / "manifest.json").read_text(encoding="utf-8")
        )
        if staged_manifest.get("domain") != DOMAIN:
            raise SystemExit("Staged manifest has an unexpected custom domain.")
        if f'DOMAIN = "{DOMAIN}"' not in (staged / "const.py").read_text(
            encoding="utf-8"
        ):
            raise SystemExit("Staged const.py does not contain the custom domain.")

        if backup.exists():
            shutil.rmtree(backup)
        had_destination = destination.exists()
        if had_destination:
            destination.replace(backup)
        try:
            staged.replace(destination)
        except Exception:
            if had_destination and backup.exists():
                backup.replace(destination)
            raise
        if backup.exists():
            shutil.rmtree(backup)

    licenses = repo_root / "LICENSES"
    licenses.mkdir(exist_ok=True)
    upstream_license = core_root / "LICENSE"
    if upstream_license.is_file():
        shutil.copy2(
            upstream_license, licenses / "Home-Assistant-Core-Apache-2.0.txt"
        )

    print(f"Mirrored {source} -> {destination} at {upstream_sha}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--upstream-sha", required=True)
    parser.add_argument("--upstream-ref", required=True)
    parser.add_argument("--core-root", type=Path, required=True)
    args = parser.parse_args()
    sync_integration(
        args.source, args.destination, args.upstream_sha, args.upstream_ref,
        args.core_root, Path.cwd()
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
