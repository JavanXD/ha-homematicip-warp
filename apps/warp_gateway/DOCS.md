# Documentation

## Current status

This is an experimental proof of concept. It starts Cloudflare's official Linux WARP client inside the app container and stores its registration state under the app's private data directory.

It does **not** currently provide an HTTP proxy, route traffic for the Homematic integration, expose a management API, or create Home Assistant entities. Do not configure the integration to use this app yet.

## Requirements

- Home Assistant OS with Supervisor and the Apps feature.
- Home Assistant Core 2026.12.3 or newer.
- aarch64 (including Raspberry Pi 5 64-bit) or amd64.
- Network access to Cloudflare's WARP registration and tunnel endpoints.
- Acceptance of Cloudflare's terms of service.

## Configuration

| Option | Default | Description |
|---|---:|---|
| `accept_tos` | `false` | Explicitly confirms acceptance of Cloudflare's terms before WARP registration. |

The app requests the NET_ADMIN Linux capability and maps /dev/net/tun. It does not use host networking, host D-Bus, host PID, or full host access.

## First start

1. Review Cloudflare's [Terms of Service](https://www.cloudflare.com/service-specific-terms-application-services/).
2. Set accept_tos to true in the app configuration.
3. Start the app manually.
4. Review the app logs for WARP registration and connection status.

The app may register a new WARP device on first start. The registration is stored persistently in the app's private data directory.

## Planned operation

The final design will expose a private HTTP CONNECT proxy to the Home Assistant network. The custom integration will use that proxy only for its own Homematic IP REST and WebSocket traffic.

A dedicated Home Assistant switch will control the integration's transport mode:

- **On:** route Homematic IP Cloud requests through the WARP proxy. If the proxy is unavailable, fail closed. Never fall back silently.
- **Off:** disable the proxy and connect directly to Homematic IP Cloud using the normal Home Assistant network path.

Off does not mean a local Access Point connection. This integration talks to Homematic IP Cloud; local Access Point communication would require a separate implementation.

The app will also provide a reconnect action and read-only diagnostics. Reconnecting WARP does not guarantee a different public egress IP.

## Troubleshooting

At this stage, only WARP daemon startup and registration are in scope. If startup fails, inspect the app logs and verify that the host supports /dev/net/tun and permits the requested NET_ADMIN capability.

## Privacy and security

The planned gateway must not expose its proxy or management API on the public internet. Credentials, registration tokens, private keys, and raw Homematic request URLs must never appear in logs or diagnostics.

## References

- [Cloudflare WARP for Linux](https://developers.cloudflare.com/warp-client/get-started/linux/)
- [Home Assistant App configuration](https://developers.home-assistant.io/docs/apps/reference/configuration/)
- [Home Assistant App security](https://developers.home-assistant.io/docs/apps/guides/security/)
