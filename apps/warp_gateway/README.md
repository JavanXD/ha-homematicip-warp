# Homematic IP WARP Gateway

> **Experimental proof of concept. Not ready for daily use.**

This Home Assistant App runs the official Cloudflare WARP Linux client in an isolated container. The current version only bootstraps the WARP daemon and persists its registration.

**Not implemented yet:** HTTP CONNECT proxy, fail-closed routing, management API, reconnect action, and Home Assistant diagnostic entities. Installing this app currently does not route Homematic IP traffic through WARP.

- Architectures: aarch64 and amd64
- Minimum Home Assistant Core: 2026.12.3
- Startup: manual
- Host networking: disabled
- Required permissions: NET_ADMIN and /dev/net/tun

See [full documentation](DOCS.md), [project roadmap](../../TODO.md), and [architecture decisions](../../docs/architecture/).
