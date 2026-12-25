"""Validate the public Home Assistant App metadata and presentation."""

from pathlib import Path
import struct
import sys

import yaml


ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "apps" / "warp_gateway"


def main() -> int:
    config = yaml.safe_load((APP / "config.yaml").read_text(encoding="utf-8"))
    required = {"name", "version", "slug", "description", "arch"}
    missing = required - config.keys()
    if missing:
        raise SystemExit(f"Missing required App keys: {sorted(missing)}")

    if config["slug"] != "homematicip_warp_gateway":
        raise SystemExit("Unexpected App slug.")
    if config["version"] != "0.2.0-alpha2":
        raise SystemExit("Unexpected App version.")
    if config["homeassistant"] != "2026.12.3":
        raise SystemExit("App minimum Core version is not the verified stable release.")
    if set(config["arch"]) != {"aarch64", "amd64"}:
        raise SystemExit("Unexpected App architecture list.")
    if config.get("host_network", False):
        raise SystemExit("The WARP App must not use host networking.")
    if config.get("boot") != "auto":
        raise SystemExit("The WARP App must start automatically after installation.")
    if "ports" in config or "ports_description" in config:
        raise SystemExit("Gateway services must remain unpublished on the host.")
    if config.get("watchdog") != "tcp://[HOST]:8765":
        raise SystemExit("The watchdog must target the internal management API port.")
    schema = config.get("schema", {})
    if schema.get("api_token") != "password":
        raise SystemExit("A required password-style API token must be configured.")
    if schema.get("mesh_token") != "password":
        raise SystemExit("A required Cloudflare Mesh connector token must be configured.")
    if schema.get("accept_tos") != "bool":
        raise SystemExit("Explicit Cloudflare terms acceptance must be a boolean option.")
    if "NET_ADMIN" not in config.get("privileged", []):
        raise SystemExit("NET_ADMIN must be explicitly declared.")
    if "/dev/net/tun" not in config.get("devices", []):
        raise SystemExit("/dev/net/tun must be explicitly mapped.")
    if config.get("stage") != "experimental":
        raise SystemExit("The App must remain marked experimental until validated.")

    for filename in ("README.md", "DOCS.md", "CHANGELOG.md", "icon.png", "logo.png"):
        if not (APP / filename).is_file():
            raise SystemExit(f"Missing App presentation file: {filename}")

    expected_dimensions = {"icon.png": (128, 128), "logo.png": (250, 100)}
    for filename, dimensions in expected_dimensions.items():
        png = (APP / filename).read_bytes()
        if png[:8] != b"\x89PNG\r\n\x1a\n":
            raise SystemExit(f"{filename} is not a PNG file.")
        actual = struct.unpack(">II", png[16:24])
        if actual != dimensions:
            raise SystemExit(
                f"{filename} dimensions are {actual}, expected {dimensions}."
            )

    for translation in (APP / "translations").glob("*.yaml"):
        if not isinstance(yaml.safe_load(translation.read_text(encoding="utf-8")), dict):
            raise SystemExit(f"Invalid translation file: {translation}")

    dockerfile = (APP / "Dockerfile").read_text(encoding="utf-8")
    if "cloudflare-mesh" not in dockerfile:
        raise SystemExit("The headless Cloudflare Mesh package must be used.")
    if "CLOUDFLARE_MESH_VERSION=2026.9.3927.0" not in dockerfile:
        raise SystemExit("Cloudflare Mesh must be pinned to the reviewed stable version.")
    for label in ('io.hass.version=', 'io.hass.type="app"', 'io.hass.arch='):
        if label not in dockerfile:
            raise SystemExit(f"Missing Home Assistant image label: {label}")

    startup = (
        APP / "rootfs" / "etc" / "s6-overlay" / "s6-rc.d" / "warp-gateway" / "run"
    ).read_text(encoding="utf-8")
    if "connector new" not in startup or "registration new" in startup:
        raise SystemExit("The App must use non-interactive Cloudflare Mesh connector enrollment.")
    if "mesh-connector-registered" not in startup:
        raise SystemExit("Mesh connector registration must persist across app restarts.")

    repository = yaml.safe_load((ROOT / "repository.yaml").read_text(encoding="utf-8"))
    if repository.get("url") != "https://github.com/JavanXD/ha-homematicip-warp":
        raise SystemExit("Invalid Home Assistant Apps repository URL.")
    if not repository.get("name") or not repository.get("maintainer"):
        raise SystemExit("Missing Home Assistant Apps repository name or maintainer.")

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    if "supervisor_add_addon_repository.svg" not in readme:
        raise SystemExit("Missing official My Home Assistant repository badge.")
    if "hacs_repository.svg" in readme:
        raise SystemExit(
            "Do not advertise this combined App/integration repository as a Marketplace integration."
        )
    if (
        "Home Assistant 2026.11" not in readme
        or "Marketplace" not in readme
        or "refuses repositories that contain Home Assistant OS Apps" not in readme
    ):
        raise SystemExit("Missing the Marketplace limitation and integration split guidance.")
    if "supervisor_apps.svg" not in readme or "redirect/supervisor_apps/" not in readme:
        raise SystemExit("Missing My Home Assistant Apps page badge.")
    if "supervisor_app.svg" not in readme or "d8576d56_homematicip_warp_gateway" not in readme:
        raise SystemExit("Missing direct My Home Assistant app page badge.")
    if "Use WARP proxy" not in readme or "WARP proxy duration" not in readme:
        raise SystemExit("Missing proxy mode switch or timer documentation.")

    if (ROOT / "addons" / "warp_gateway").exists():
        raise SystemExit("Legacy addons/warp_gateway directory still exists.")

    print("Home Assistant App metadata and presentation checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
