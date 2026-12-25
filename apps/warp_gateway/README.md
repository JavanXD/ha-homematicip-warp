# Homematic IP WARP Gateway

> **Experimental. Runtime and fail-closed behaviour still require validation on Home Assistant OS.**

This Home Assistant App runs Cloudflare's headless Mesh client in an isolated container. It provides an authenticated, Homematic-only HTTP CONNECT proxy and a local management API. A dedicated firewall restricts the unprivileged proxy process to the CloudflareWARP interface for public egress.

The custom Homematic IP integration contains a per-config-entry transport for this proxy, including REST, lookup and WebSocket traffic. End-to-end HAOS validation is still pending.

- Architectures: aarch64 and amd64
- Minimum Home Assistant Core: 2026.12.3
- Host networking: disabled
- Host port mappings: none declared
- Required permissions: NET_ADMIN and /dev/net/tun
- Required configuration: Cloudflare Mesh connector token, local API token and explicit terms acceptance

Create a Mesh node in **Cloudflare dashboard → Networking → Mesh → Add participant → Add node** and use its connector token as mesh_token. Generate a separate random api_token for communication between the app and integration.

See [full documentation](DOCS.md), [changelog](CHANGELOG.md), [project roadmap](../../TODO.md), and [architecture decisions](../../docs/architecture/).


## Network exposure

The gateway does not publish host ports. Its authenticated CONNECT proxy and management API are intended to be reachable only from the Home Assistant app network. Before starting the proxy, a DNS guard verifies that every configured resolver is a Cloudflare WARP local DNS endpoint. A Docker, router, public or otherwise unexpected resolver keeps the proxy stopped. Do not add host port mappings or expose either service to the LAN or internet.

## Runtime verification

A repeatable HAOS smoke test is available at [scripts/haos_smoke_test.py](scripts/haos_smoke_test.py). Run it from Home Assistant Core or another container on the app network after startup. It checks the authenticated management status and makes an independent HTTPS CONNECT request that must report `warp=on`. See [runtime test instructions](DOCS.md#haos-runtime-smoke-test). This does not replace firewall, DNS failover, IPv6, WebSocket, or full integration testing.
