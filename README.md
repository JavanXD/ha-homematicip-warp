# Homematic IP Cloud over Cloudflare WARP

![Homematic IP WARP Gateway](apps/warp_gateway/logo.png)

[![Add repository to Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FJavanXD%2Fha-homematicip-warp)
[![Open the Homematic IP WARP Gateway app](https://my.home-assistant.io/badges/supervisor_app.svg)](https://my.home-assistant.io/redirect/supervisor_app/?app=d8576d56_homematicip_warp_gateway)
[![CI](https://github.com/JavanXD/ha-homematicip-warp/actions/workflows/ci.yml/badge.svg)](https://github.com/JavanXD/ha-homematicip-warp/actions/workflows/ci.yml)
[![App build](https://github.com/JavanXD/ha-homematicip-warp/actions/workflows/app-ci.yml/badge.svg)](https://github.com/JavanXD/ha-homematicip-warp/actions/workflows/app-ci.yml)
[![Open HACS repository](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=JavanXD&repository=ha-homematicip-warp&category=integration)

An experimental Home Assistant project that will route only Homematic IP Cloud traffic through a dedicated Cloudflare WARP tunnel. All unrelated Home Assistant traffic will keep using the normal network path.

> [!WARNING]
> **Early development. Not ready for production.** The current app only starts the WARP daemon. It does not expose a proxy, and the custom integration does not yet support proxy transport. Do not install this on a production Home Assistant system.

## Components

| Component | Purpose | Status |
|---|---|---|
| **Homematic IP WARP Gateway** | Isolated Cloudflare WARP tunnel app | Experimental bootstrap |
| **Homematic IP Cloud WARP** | HACS custom integration based on the upstream integration | Proxy not implemented |

### Home Assistant App

First use **Add repository**. Once the repository has been added and the app store refreshed, use **Open app** to jump to the app page, or open **Settings → Apps → Install app** and select *Homematic IP WARP Gateway*.

- [App introduction](apps/warp_gateway/README.md)
- [App documentation](apps/warp_gateway/DOCS.md)
- [App changelog](apps/warp_gateway/CHANGELOG.md)

### HACS custom integration

The HACS button opens the custom repository dialog. The integration is a separate copy of the upstream Homematic IP Cloud integration and is not yet ready to proxy traffic.

## Planned Use WARP proxy switch

A switch entity in Home Assistant will control the route used by this integration:

| Switch state | Homematic IP traffic |
|---|---|
| **On** | Use the WARP proxy. If the proxy fails, block the request instead of falling back. |
| **Off** | Bypass the proxy and connect directly to Homematic IP Cloud. |

Switching off means **direct cloud access**, not local communication with the physical Access Point. Local Access Point support is a different feature and is not implied by disabling the proxy.

The switch will persist its state per config entry and reload the integration transport cleanly when changed. Existing users will default to direct mode until they explicitly enable WARP.

## Architecture

- `apps/warp_gateway/`: Home Assistant App containing the isolated WARP tunnel.
- `custom_components/homematicip_cloud_warp/`: upstream-synchronised HACS integration.
- `patches/homeassistant-integration/`: durable project-owned patches applied after upstream sync.
- `scripts/sync_upstream.py`: stages and validates the upstream integration.
- `scripts/apply_patches.py`: validates and applies project patches.
- `docs/architecture/`: reviewed architecture decision records.
- `TODO.md`: source of truth for the roadmap and step-by-step reviews.

## Compatibility

- Latest stable Home Assistant Core verified: **2026.12.3**.
- App minimum Core version: **2026.12.3**.
- App architectures: **aarch64** and **amd64**.
- Home Assistant OS / Supervisor required for the App. The HACS integration is separate.

The version pin is checked against the official [Home Assistant stable version manifest](https://version.home-assistant.io/stable.json). The 2026.12.4 milestone is not treated as released until it appears in the stable channel.

## Security model

Only the Homematic IP integration may use the future proxy. No global Home Assistant HTTP client, host default route, DNS configuration, or host network settings may be modified. Proxy mode must fail closed; direct mode is an explicit user choice.

## Development status

See [TODO.md](TODO.md) for completed work, open tasks, and review notes. See [gateway diagnostics design](docs/gateway-diagnostics.md) for the planned reconnect button and diagnostic entities.

This project is not affiliated with eQ-3, Homematic IP, Home Assistant, or Cloudflare. Upstream source licenses and copyright notices remain with their respective authors.
