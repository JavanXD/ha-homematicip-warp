#!/usr/bin/env python3
"""Synchronise the Homematic IP Cloud integration from Home Assistant Core."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import sys

DOMAIN = "homematicip_cloud_warp"
UPSTREAM_DOMAIN = "homematicip_cloud"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--upstream-sha", required=True)
    parser.add_argument("--core-root", type=Path, required=True)
    args = parser.parse_args()

    source = args.source.resolve()
    destination = args.destination.resolve()
    if not (source / "manifest.json").is_file() or not (source / "const.py").is_file():
        raise SystemExit(f"Upstream integration not found or incomplete: {source}")

    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(
        source,
        destination,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"),
    )

    manifest_path = destination / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("domain") != UPSTREAM_DOMAIN:
        raise SystemExit(
            f"Unexpected upstream domain: {manifest.get('domain')!r}; "
            "review the sync script before proceeding."
        )
    manifest["domain"] = DOMAIN
    manifest["name"] = "HomematicIP Cloud WARP"
    manifest["version"] = f"0.1.0-dev.{args.upstream_sha[:7]}"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    const_path = destination / "const.py"
    const_text = const_path.read_text(encoding="utf-8")
    expected = f'DOMAIN = "{UPSTREAM_DOMAIN}"'
    if expected not in const_text:
        raise SystemExit(
            "Could not safely rewrite DOMAIN in upstream const.py. "
            "The upstream layout may have changed."
        )
    const_path.write_text(
        const_text.replace(expected, f'DOMAIN = "{DOMAIN}"', 1),
        encoding="utf-8",
    )

    # Make the parallel integration distinguishable in the setup UI.
    strings_path = destination / "strings.json"
    if strings_path.exists():
        text = strings_path.read_text(encoding="utf-8")
        strings_path.write_text(
            text.replace("HomematicIP Cloud", "HomematicIP Cloud WARP"),
            encoding="utf-8",
        )

    licenses = Path("LICENSES")
    licenses.mkdir(exist_ok=True)
    upstream_license = args.core_root / "LICENSE"
    if upstream_license.is_file():
        shutil.copy2(upstream_license, licenses / "Home-Assistant-Core-Apache-2.0.txt")

    metadata = {
        "repository": "home-assistant/core",
        "path": "homeassistant/components/homematicip_cloud",
        "ref": "dev",
        "commit": args.upstream_sha,
        "custom_domain": DOMAIN,
    }
    destination.joinpath("upstream.json").write_text(
        json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
    )

    print(f"Mirrored {source} -> {destination} at {args.upstream_sha}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
