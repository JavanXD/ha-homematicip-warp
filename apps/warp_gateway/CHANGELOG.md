# Changelog

All notable changes to this app are documented here.

## 0.2.0-alpha1

- Switch to Cloudflare's headless cloudflare-mesh package.
- Add an authenticated, Homematic-only HTTP CONNECT proxy.
- Restrict proxy egress with an IPv4/IPv6 owner-based firewall.
- Add an authenticated local status and reconnect API.
- Add Cloudflare egress IP, country, colo, and reconnect result probing.
- Keep host port mappings disabled.

## 0.1.0-alpha1

- Initial experimental WARP daemon bootstrap.
- Persistent WARP registration in app-private storage.
- aarch64 and amd64 build targets.
- No proxy or integration routing was provided.
