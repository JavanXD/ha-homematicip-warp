# Homematic IP WARP Gateway

> **Experimental. Runtime and fail-closed behaviour still require validation on Home Assistant OS.**

This Home Assistant App runs Cloudflare's headless WARP client in an isolated container. It provides an authenticated, Homematic-only HTTP CONNECT proxy and a local management API. A dedicated firewall restricts the unprivileged proxy process to the CloudflareWARP interface for public egress.

The custom Homematic IP integration has not yet been connected to this proxy. Do not configure the integration to use it yet.

- Architectures: aarch64 and amd64
- Minimum Home Assistant Core: 2026.12.3
- Host networking: disabled
- Host port mappings: disabled
- Required permissions: NET_ADMIN and /dev/net/tun
- Required configuration: API token of at least 32 characters

See [full documentation](DOCS.md), [changelog](CHANGELOG.md), [project roadmap](../../TODO.md), and [architecture decisions](../../docs/architecture/).
