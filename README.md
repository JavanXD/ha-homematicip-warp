# Homematic IP over Cloudflare WARP for Home Assistant

An experimental Home Assistant OS add-on and HACS custom integration that routes only Homematic IP Cloud traffic through a dedicated Cloudflare WARP tunnel. All other Home Assistant traffic remains on the host's normal network path.

> **Status: early development. Do not install in a production Home Assistant instance yet.**
>
> The repository is being bootstrapped. Proxy support for both the Homematic IP REST client and its WebSocket connection is not implemented yet.

## Design

- `warp_gateway/`: Home Assistant OS add-on. Runs the WARP tunnel and exposes a private HTTP CONNECT proxy.
- `custom_components/homematicip_cloud_warp/`: upstream-synchronised copy of Home Assistant's Homematic IP Cloud integration, with a small, isolated proxy patch.
- `scripts/sync_upstream.py`: stages and validates a mirror of the integration from Home Assistant Core.
- `patches/homeassistant-integration/`: durable project-owned unified diffs, reapplied after every upstream sync.
- `scripts/apply_patches.py`: checks all overlays before applying them, and fails closed if upstream changes invalidate a patch.
- `docs/gateway-diagnostics.md`: planned gateway reconnect button, status sensors, egress diagnostics, and local API security requirements.
- `.github/workflows/upstream-sync.yml`: scheduled and manual synchronisation pinned to Home Assistant Core 2026.12.3, with validation.

## Traffic model

Only the custom integration's own REST and WebSocket clients should use the proxy. We must not change Home Assistant's global HTTP session, default route, DNS, or host networking.

The integration must fail closed when proxy mode is enabled: it must not silently fall back to the direct connection.

## Upstream sources

- Home Assistant Core: https://github.com/home-assistant/core/tree/2026.12.3/homeassistant/components/homematicip_cloud
- Homematic IP Python library: https://github.com/hahn-th/homematicip-rest-api

The upstream integration and library are licensed by their respective maintainers. Their licenses and copyright notices must be retained in mirrored files. This project is not affiliated with eQ-3, Homematic IP, Home Assistant, or Cloudflare.

## Development

The upstream mirror, sync tests, CI, overlay patch mechanism, and an experimental WARP container bootstrap are in place. The CONNECT proxy, fail-closed routing, management API, integration transport patch, and Home Assistant control/diagnostic entities are not implemented yet. Do not install the add-on for production use. The reconnect and diagnostics design is documented in `docs/gateway-diagnostics.md`. Before release, test HTTP and WebSocket proxying, proxy failure, reconnect behaviour, egress verification, cooldown/rate limiting, and direct-traffic isolation.
