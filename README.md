# Homematic IP Cloud over Cloudflare WARP

![Homematic IP WARP Gateway](apps/warp_gateway/logo.svg)

[![Add repository to Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FJavanXD%2Fha-homematicip-warp)
[![Open Home Assistant Apps](https://my.home-assistant.io/badges/supervisor_apps.svg)](https://my.home-assistant.io/redirect/supervisor_apps/)
[![Open Homematic IP WARP Gateway](https://my.home-assistant.io/badges/supervisor_app.svg)](https://my.home-assistant.io/redirect/supervisor_app/?app=d8576d56_homematicip_warp_gateway)
[![CI](https://github.com/JavanXD/ha-homematicip-warp/actions/workflows/ci.yml/badge.svg)](https://github.com/JavanXD/ha-homematicip-warp/actions/workflows/ci.yml)
[![App build](https://github.com/JavanXD/ha-homematicip-warp/actions/workflows/app-ci.yml/badge.svg)](https://github.com/JavanXD/ha-homematicip-warp/actions/workflows/app-ci.yml)

An experimental Home Assistant integration and isolated Cloudflare WARP gateway that route only Homematic IP Cloud traffic through WARP. All unrelated Home Assistant traffic remains on the normal network path.

> [!WARNING]
> **Experimental. Do not use in production yet.** The authenticated CONNECT proxy, fail-closed firewall, management API, integration transport adapter, WARP switch, timer and diagnostic entities are implemented. Multi-architecture image builds pass, but HAOS runtime, kill-switch leak testing and end-to-end Homematic validation are still outstanding.

## Components

| Component | Purpose | Status |
|---|---|---|
| **Homematic IP WARP Gateway** | Headless Cloudflare WARP, authenticated CONNECT proxy, management API and egress firewall | Experimental, runtime validation pending |
| **Homematic IP Cloud WARP** | HACS integration with per-entry proxy transport and WARP controls | Implemented, end-to-end validation pending |

### Home Assistant App

First use **Add repository**. Once the repository has been added and the app store refreshed, use **Open app** to jump to the app page, or open **Settings → Apps → Install app** and select *Homematic IP WARP Gateway*. The app requires a Cloudflare Mesh connector token from **Cloudflare dashboard → Networking → Mesh → Add participant → Add node**, plus a separate random local API token. See the [app setup guide](apps/warp_gateway/DOCS.md).

- [App introduction](apps/warp_gateway/README.md)
- [App documentation](apps/warp_gateway/DOCS.md)
- [App changelog](apps/warp_gateway/CHANGELOG.md)

The app currently builds from its Dockerfile on the Home Assistant host. Prebuilt GHCR images will be published after HAOS runtime and fail-closed tests pass.

### Custom integration distribution

This repository currently combines a Home Assistant OS App (`apps/`) and a custom integration (`custom_components/`). Home Assistant 2026.11 and later use the built-in Marketplace, which refuses repositories that contain Home Assistant OS Apps. The integration therefore cannot currently be installed from this combined repository through Marketplace or listed in its catalog. The App remains installable as a separate App repository.

If Marketplace distribution is desired, the integration must first be moved into its own public repository containing one integration, its `hacs.json`, README and release metadata. Until that split is completed, do not rely on the former HACS repository button or treat Marketplace installation as supported. See [TODO.md](TODO.md) for the distribution task and current release gates.

## WARP proxy controls

The **Use WARP proxy** switch controls the route used by this integration:

| Switch state | Homematic IP traffic |
|---|---|
| **On** | Use the WARP proxy for REST, URL lookup, registration and WebSocket traffic. If the proxy fails, block the request instead of falling back. |
| **Off** | Bypass the proxy and connect directly to Homematic IP Cloud. |

Switching off means **direct cloud access**, not local communication with the physical Access Point. Local Access Point support is a different feature and is not implied by disabling the proxy.

The switch persists its state per config entry and reloads only that integration entry. Existing users default to direct mode. The **WARP proxy duration** number controls the automatic return timer: 60 minutes by default, or 0 for no automatic expiry. When the switch is turned on with a non-zero duration, it automatically returns to direct mode when the timer expires. The remaining time, expiry, egress IP, country, Cloudflare colo, reconnect count, cooldown, proxy health and last IP-change result are exposed as diagnostic entities. A **Reconnect WARP** button requests a tunnel reconnect, but a new public IP is not guaranteed. If the goal is a different egress IP, reconnect first and check the egress-IP-changed binary sensor before relying on WARP mode. The switch itself only changes this integration's route; it does not force an IP rotation.

## Architecture

- `apps/warp_gateway/`: Home Assistant App containing the isolated WARP tunnel.
- `custom_components/homematicip_cloud_warp/`: upstream-synchronised HACS integration.
- `patches/homeassistant-integration/`: commit-pinned project-owned source overlays applied after upstream sync.
- `scripts/sync_upstream.py`: stages and validates the upstream integration.
- `scripts/apply_patches.py`: validates the upstream pin and applies project overlays.
- `docs/architecture/`: reviewed architecture decision records.
- `TODO.md`: source of truth for the roadmap and step-by-step reviews.

## Compatibility

- Latest stable Home Assistant Core verified: **2026.12.3**.
- App minimum Core version: **2026.12.3**.
- App architectures: **aarch64** and **amd64**.
- Home Assistant OS / Supervisor required for the App. The HACS integration is separate.

The version pin is checked against the official [Home Assistant stable version manifest](https://version.home-assistant.io/stable.json). The 2026.12.4 milestone is not treated as released until it appears in the stable channel.

## Security model

Only the Homematic IP integration uses the proxy. Its HTTPX client and WebSocket session are per config entry. The app proxy accepts authenticated CONNECT requests only for Homematic Cloud domains and Cloudflare's egress trace endpoint. Its dedicated unprivileged process is restricted by IPv4/IPv6 firewall rules to the CloudflareWARP interface for public traffic. The app's host port mappings are disabled. The firewall and WARP interface behaviour still require live HAOS leak testing.

## Staged HAOS validation

Follow the [staged installation, upgrade and rollback guide](docs/HAOS-STAGED-TEST.md) when testing on a non-production HAOS host. It includes a direct-mode baseline, short-duration proxy activation, and a rollback path.

## Security automation

Dependabot checks GitHub Actions, the gateway Dockerfile and pinned Python CI requirements weekly. Version updates have a seven-day cooldown; vulnerability-driven security updates are not delayed. GitHub Actions patch/minor dependency PRs are eligible for auto-merge only after CI checks complete successfully. Home Assistant and Homematic runtime dependency changes, Docker updates, major upgrades and arbitrary code changes are not auto-merged. Scheduled zizmor, pip-audit and CodeQL workflows provide additional checks. CI also runs Home Assistant hassfest, Ruff, yamllint, actionlint, ShellCheck, Hadolint and a dedicated Home Assistant App metadata validator. Any narrowly scoped upstream test-environment advisory exceptions are documented in [docs/security-exceptions.md](docs/security-exceptions.md). See TODO.md for repository settings that still require owner action.

## Development status

See [TODO.md](TODO.md) for completed work, open tasks, and review notes. See [gateway documentation](apps/warp_gateway/DOCS.md), [proxy transport design](docs/architecture/ADR-0002-integration-transport.md), and [proxy switch design](docs/architecture/ADR-0003-proxy-mode-switch.md) for implementation details.

This project is not affiliated with eQ-3, Homematic IP, Home Assistant, or Cloudflare. Upstream source licenses and copyright notices remain with their respective authors.

## Third-party notices

The Homematic IP Python dependency is licensed under GPL-3.0-or-later. See [third-party notices](THIRD_PARTY_NOTICES.md) and the included [license text](LICENSES/GPL-3.0-or-later.txt).

