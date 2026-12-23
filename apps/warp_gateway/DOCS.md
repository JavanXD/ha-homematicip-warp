# Documentation

## Current status

The app now contains an authenticated HTTP CONNECT proxy, a local management API, and an owner-based IPv4/IPv6 egress firewall for the unprivileged proxy process. It is still experimental until the multi-architecture build, HAOS runtime, kill-switch and end-to-end integration tests pass.

The custom integration now contains the per-entry proxy transport and controls. However, the combined app/integration path has not yet been validated on a real HAOS installation. Keep this project experimental and do not use it for production traffic until the runtime and packet-capture tests pass.

## Image delivery

The current development configuration intentionally omits a published image reference, so Supervisor builds the Dockerfile on the Home Assistant host when the app is installed. GitHub Actions verifies amd64 and aarch64 builds, but GHCR publication is deferred until the WARP daemon, firewall and end-to-end traffic have passed HAOS runtime testing.

## Requirements

- Home Assistant OS with Supervisor and the Apps feature.
- Home Assistant Core 2026.12.3 or newer.
- aarch64 (including Raspberry Pi 5 64-bit) or amd64.
- Network access to Cloudflare WARP registration and tunnel endpoints.
- Acceptance of Cloudflare's terms of service.
- A strong API token of at least 32 characters.

## App configuration

Generate a token, for example on a trusted Linux/macOS terminal:

```sh
openssl rand -hex 32
```

Set the result as `api_token` in the app configuration. Use the same token when configuring the Homematic IP integration. Do not paste it into logs, screenshots, issue reports, or public diagnostics.

| Option | Required | Description |
|---|---:|---|
| `accept_tos` | Yes | Explicitly confirms acceptance of Cloudflare's terms before WARP registration. Default: false. |
| `api_token` | Yes | Shared secret for the proxy and management API. Minimum 32 characters. |

The app uses Cloudflare's headless `cloudflare-mesh` package. Its WARP registration is persisted in the app's private `/data` directory.

## Internal endpoints

The app exposes services only on the Home Assistant app network. No host ports are declared in the app manifest, so the proxy and management API cannot be exposed through the Supervisor port-mapping UI. Do not add host port mappings or public forwarding. The default hostname is d8576d56-homematicip-warp-gateway. Home Assistant derives the eight-character repository ID from the lowercase repository URL and uses it as the app's internal DNS prefix. Keep the repository URL stable; changing it changes the internal hostname.

| Service | Internal endpoint | Authentication |
|---|---|---|
| HTTP CONNECT proxy | `http://homematicip_warp_gateway:8080` | HTTP Basic, username `warp`, password = `api_token` |
| Management API | `http://homematicip_warp_gateway:8765` | Bearer token |

The proxy accepts CONNECT only. Its current destination allowlist is limited to Homematic Cloud domains (`*.homematic.com`, `*.homematic-ip.com`) and Cloudflare's trace endpoint (`www.cloudflare.com:443`). Allowed Homematic ports are 443, 6969, 8888, and 48335. It rejects private, loopback, link-local, reserved, and non-global resolved destination addresses.

The app installs firewall rules for the dedicated unprivileged proxy UID. That UID may send public traffic only over the `CloudflareWARP` interface. Direct DNS to external resolvers is blocked; loopback WARP DNS and traffic to private app-network addresses are allowed. IPv4 and IPv6 are both covered. The WARP daemon itself runs separately and retains the direct network access it needs to establish the tunnel.

This firewall design is a security boundary that still requires runtime verification on the target HAOS version. Do not treat a successful image build as proof that no traffic can leak.

## Management API

All endpoints require `Authorization: Bearer <api_token>`.

### Read status

`GET /api/v1/status`

Returns WARP connection state, proxy health, current egress IP, country, Cloudflare colo, probe latency, last successful probe, reconnect count, last reconnect result, and remaining reconnect cooldown.

The egress probe is performed through the authenticated local CONNECT proxy. It requires Cloudflare's trace response to report `warp=on`.

### Reconnect WARP

`POST /api/v1/reconnect`

Disconnects and reconnects the WARP client, waits up to 60 seconds, and probes the egress IP again through the proxy. Reconnect requests are serialized and limited by a five-minute cooldown. A successful reconnect does not guarantee a new egress IP; the response explicitly reports whether the observed IP changed.

The API does not expose arbitrary shell commands or a generic proxy configuration endpoint.

## Home Assistant controls

The custom integration exposes these controls per Homematic IP config entry:

- **Use WARP proxy** switch. Off means direct Homematic IP Cloud traffic; On means proxy-only with no direct fallback.
- **Proxy duration** number. Default 60 minutes; 0 disables automatic expiry.
- When the switch is turned on with a non-zero duration, it automatically returns to direct mode when the timer expires. The remaining time and expiry timestamp will be visible as sensors.
- **Reconnect WARP** button and diagnostics for WARP state, proxy health, egress IP, country, colo, latency, last reconnect, IP-change result, and cooldown.

These Home Assistant entities are implemented in the custom integration. Their runtime behaviour and timer recovery still require end-to-end HAOS testing.

## First start

1. Review Cloudflare's terms of service.
2. Set `accept_tos` to true after reviewing Cloudflare's terms.
3. Generate a strong API token and set `api_token`.
4. Start the app.
5. Review the app logs. WARP must connect and the `CloudflareWARP` interface must exist before the proxy is started.
6. Confirm the API reports a healthy proxied egress before connecting the integration.

## Troubleshooting

- If WARP does not connect, inspect the app logs and verify that `/dev/net/tun` and `NET_ADMIN` are available.
- If the proxy does not start, verify that the WARP interface exists and the API token is at least 32 characters.
- If DNS fails, do not disable the DNS firewall rules as a workaround. Check whether WARP's local DNS stub is active.
- If status reports `proxy_healthy: false`, the app cannot confirm a WARP egress path. The proxy must remain fail-closed.
- If a reconnect keeps the same egress IP, this is expected behaviour for WARP and does not mean the reconnect failed.

## Privacy and security

The proxy is not a general-purpose open proxy. It requires authentication, accepts only CONNECT, restricts destinations and ports, and is not published on a host port. API tokens, WARP registration credentials, and full request URLs must never be logged or included in diagnostics.

The integration must use this proxy only for its own Homematic traffic. No global Home Assistant HTTP client, host route, or host DNS configuration may be changed.

## References

- [Cloudflare WARP for Linux](https://developers.cloudflare.com/warp-client/get-started/linux/)
- [Cloudflare headless Linux client](https://developers.cloudflare.com/cloudflare-one/team-and-resources/devices/cloudflare-one-client/download/)
- [Home Assistant App configuration](https://developers.home-assistant.io/docs/apps/reference/configuration/)
- [Home Assistant App security](https://developers.home-assistant.io/docs/apps/guides/security/)
