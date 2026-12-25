#!/usr/bin/env python3
"""Build a Marketplace-ready, integration-only repository snapshot."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import subprocess

SOURCE_REPOSITORY = "https://github.com/JavanXD/ha-homematicip-warp"
TARGET_REPOSITORY = "https://github.com/JavanXD/homematicip-cloud-warp"
DOMAIN = "homematicip_cloud_warp"


def package_integration(repository_root: Path, output: Path) -> None:
    """Create a clean repository containing only the custom integration."""
    repository_root = repository_root.resolve()
    output = output.resolve()
    integration_source = (
        repository_root / "custom_components" / DOMAIN
    )
    manifest_source = integration_source / "manifest.json"
    if not manifest_source.is_file():
        raise SystemExit(f"Integration manifest not found: {manifest_source}")

    manifest = json.loads(manifest_source.read_text(encoding="utf-8"))
    if manifest.get("domain") != DOMAIN:
        raise SystemExit("Unexpected integration domain.")
    homematic_requirement = next(
        (
            requirement
            for requirement in manifest.get("requirements", [])
            if requirement.startswith("homematicip>=")
        ),
        None,
    )
    if homematic_requirement is None:
        raise SystemExit("Integration manifest has no supported homematicip minimum.")
    requirements_source = repository_root / "requirements-ci.txt"
    if not requirements_source.is_file():
        raise SystemExit("Missing requirements-ci.txt.")
    requirements_ci = requirements_source.read_text(encoding="utf-8")
    tested_homematic_pins = [
        line
        for line in requirements_ci.splitlines()
        if line.startswith("homematicip==")
    ]
    if len(tested_homematic_pins) != 1:
        raise SystemExit("CI requirements must contain exactly one homematicip pin.")
    tested_version = tested_homematic_pins[0].partition("==")[2]
    minimum_version = homematic_requirement.partition(">=")[2]
    if tested_version != minimum_version:
        raise SystemExit(
            "The tested homematicip pin must match the integration minimum."
        )

    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)

    custom_components = output / "custom_components"
    custom_components.mkdir()
    shutil.copytree(
        integration_source,
        custom_components / DOMAIN,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"),
    )

    try:
        source_revision = subprocess.run(
            ["git", "rev-parse", "--short=12", "HEAD"],
            cwd=repository_root,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        source_revision = "local"
    manifest["version"] = f"0.1.0-alpha1+{source_revision}"
    manifest["documentation"] = TARGET_REPOSITORY
    manifest["issue_tracker"] = f"{TARGET_REPOSITORY}/issues"
    (custom_components / DOMAIN / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    for filename in ("hacs.json",):
        source = repository_root / filename
        if not source.is_file():
            raise SystemExit(f"Missing required integration metadata: {filename}")
        shutil.copy2(source, output / filename)

    for filename in ("THIRD_PARTY_NOTICES.md", "LICENSE"):
        source = repository_root / filename
        if source.is_file():
            shutil.copy2(source, output / filename)

    licenses = repository_root / "LICENSES"
    if licenses.is_dir():
        shutil.copytree(licenses, output / "LICENSES")

    tests = output / "tests"
    tests.mkdir()
    shutil.copy2(
        repository_root / "tests" / "test_egress_throttle.py",
        tests / "test_egress_throttle.py",
    )

    (output / "requirements-ci.txt").write_text(
        requirements_ci,
        encoding="utf-8",
    )

    (output / "README.md").write_text(
        f"""# Homematic IP Cloud WARP

A Home Assistant custom integration for Homematic IP Cloud with an optional,
per-config-entry Cloudflare WARP gateway transport.

> Experimental. A real HAOS installation, end-to-end Homematic traffic and
> IPv4/IPv6/DNS leak testing are still required before production use.

## Installation

1. Install the separate [Homematic IP WARP Gateway App]({SOURCE_REPOSITORY})
   from its Home Assistant Apps repository.
2. Install this integration through Home Assistant Marketplace/HACS.
3. Restart Home Assistant and add **HomematicIP Cloud WARP**.
4. Register the Homematic IP Access Point normally. WARP is disabled by default.
5. In integration options, configure the gateway hostname and the local API
   token from the App.
6. Enable **Use WARP proxy** only after the App reports WARP Connected and
   proxy healthy.

The App requires a Cloudflare Mesh connector token and a separate local API
token. Only the local API token is entered into this integration. See the
[gateway setup guide]({SOURCE_REPOSITORY}/blob/main/apps/warp_gateway/DOCS.md).

## Routing behaviour

- Off: direct Homematic IP Cloud access.
- On: Homematic REST, lookup and WebSocket traffic uses the authenticated
  gateway proxy. There is no direct fallback.
- Temporary proxy mode can automatically return to direct mode after the
  configured duration.
- Other Home Assistant traffic is not routed through WARP.

## Compatibility

- Home Assistant Core 2026.12.3 or newer.
- The integration declares the Home Assistant-managed dependency
  {homematic_requirement}.
- The gateway App is maintained in the separate source repository.

## Security

The integration stores the local API token in Home Assistant config-entry
options, uses a dedicated per-entry HTTP client, keeps TLS verification
enabled, and does not change global proxy or DNS settings. Do not publish
API tokens, Homematic authentication tokens or diagnostic payloads.

See [third-party notices](THIRD_PARTY_NOTICES.md) and [license details](LICENSES/).
""",
        encoding="utf-8",
    )

    (output / "CHANGELOG.md").write_text(
        "# Changelog\n\n"
        "## 0.1.0-alpha1\n\n"
        "- Initial integration-only Marketplace distribution snapshot.\n"
        "- Per-entry authenticated WARP proxy transport for REST and WebSocket.\n"
        "- Direct mode remains the default; proxy mode fails closed.\n",
        encoding="utf-8",
    )

    workflow_dir = output / ".github" / "workflows"
    workflow_dir.mkdir(parents=True)
    (workflow_dir / "ci.yml").write_text(
        """name: Integration CI

on:
  push:
  pull_request:

permissions: {}

jobs:
  test:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Check out repository
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - name: Set up Python
        uses: actions/setup-python@83679a892e2d95755f2dac6acb0bfd1e9ac5d548 # v6.1.0
        with:
          python-version: "3.14"
          cache: pip
          cache-dependency-path: requirements-ci.txt
      - name: Install dependencies
        run: python -m pip install -r requirements-ci.txt
      - name: Compile integration
        run: python -m compileall -q custom_components
      - name: Run integration transport tests
        run: python -m unittest discover -s tests -v
""",
        encoding="utf-8",
    )

    if (output / "apps").exists():
        raise SystemExit("App files must never be included in the integration repository.")
    print(f"Prepared integration-only repository at {output}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repository-root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    package_integration(args.repository_root, args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
