# Documentation

## Current status

The app contains an authenticated HTTP CONNECT proxy, a local management API, and an owner-based IPv4/IPv6 egress firewall for the unprivileged proxy process. The integration contains per-entry REST, lookup and WebSocket proxy transports. The complete system remains experimental until HAOS runtime, kill-switch and end-to-end Homematic tests pass.

## Image delivery

The app builds from its Dockerfile on the Home Assistant host. GitHub Actions verifies amd64 and aarch64 images. GHCR publication remains deferred until the WARP daemon, firewall and end-to-end traffic pass HAOS runtime testing.

## Requirements

- Home Assistant OS with Supervisor and the Apps feature.
- Home Assistant Core 2026.12.3 or newer.
- aarch64 (including Raspberry Pi 5 64-bit) or amd64.
- A Cloudflare account with Cloudflare Mesh enabled.
- A Mesh node connector token created under **Cloudflare dashboard → Networking → Mesh → Add participant → Add node**.
- Acceptance of Cloudflare's terms of service.

## App configuration

The app requires two independent secrets. They serve different purposes and must not be reused outside this app:

1. **mesh_token**: the connector token generated for the Cloudflare Mesh node. This enrolls the gateway with Cloudflare. Treat it as a secret.
2. **api_token**: a random secret shared only between the app's local proxy/management API and this integration. Generate it on a trusted machine:

   ```sh
   openssl rand -hex 32
   ```

Set both values in the app configuration. Set accept_tos to true only after reviewing Cloudflare's terms. Do not paste either token into logs, screenshots, issue reports, or public diagnostics.

| Option | Required | Description |
|---|---:|---|
| accept_tos | Yes | Explicitly confirms acceptance of Cloudflare's terms. Default: false. |
| mesh_token | Yes | Cloudflare Mesh connector token. Stored only in app configuration and passed to warp-cli connector new. |
| api_token | Yes | Shared local proxy and management API secret. Minimum 32 characters. |

The app uses Cloudflare's headless cloudflare-mesh package. Its connector registration and client state are persisted in the app's private /data directory. A marker prevents creating a new Mesh connector on every restart.

## Internal endpoints

The app exposes services only on the Home Assistant app network. No host ports are declared in the app manifest, so the proxy and management API cannot be exposed through the Supervisor port-mapping UI. The default internal hostname is d8576d56-homematicip-warp-gateway. Home Assistant derives the eight-character repository ID from the lowercase repository URL and uses it as the app's internal DNS prefix. Keep the repository URL stable; changing it changes the internal hostname.

| Service | Internal endpoint | Authentication |
|---|---|---|
| HTTP CONNECT proxy | http://d8576d56-homematicip-warp-gateway:8080 | HTTP Basic, username warp, password = api_token |
| Management API | http://d8576d56-homematicip-warp-gateway:8765 | Bearer token |

The proxy accepts CONNECT only. Its current destination allowlist is limited to Homematic Cloud domains (*.homematic.com, *.homematic-ip.com) and Cloudflare's trace endpoint (www.cloudflare.com:443). Allowed Homematic ports are 443, 6969, 8888, and 48335. It rejects private, loopback, link-local, reserved, and non-global resolved destination addresses.

The app installs firewall rules for the dedicated unprivileged proxy UID. That UID may send public traffic only over the CloudflareWARP interface. Direct DNS to external resolvers is blocked; loopback WARP DNS and traffic to private app-network addresses are allowed. IPv4 and IPv6 are both covered. The WARP daemon itself runs separately and retains the direct network access it needs to establish the tunnel.

The proxy supervisor also validates `/etc/resolv.conf` before starting the unprivileged proxy. Every configured nameserver must be one of Cloudflare One Client's documented local DNS proxy addresses: `127.0.2.2`, `127.0.2.3`, `fd01:db8:1111::2`, or `fd01:db8:1111::3`. Docker's embedded resolver, a router resolver, public DNS servers, malformed entries, or an empty resolver list cause startup to fail closed. This prevents the proxy from silently using a non-WARP DNS fallback. See [Cloudflare's client DNS architecture](https://developers.cloudflare.com/cloudflare-one/team-and-resources/devices/cloudflare-one-client/configure/route-traffic/client-architecture/).

This firewall design is a security boundary that still requires runtime verification on the target HAOS version. Do not treat a successful image build as proof that no traffic can leak.

## Management API

All endpoints require Authorization: Bearer <api_token>.

### Read status

GET /api/v1/status

Returns WARP connection state, proxy health, current egress IP, country, Cloudflare colo, probe latency, last successful probe, reconnect count, last reconnect result, and remaining reconnect cooldown.

The egress probe is performed through the authenticated local CONNECT proxy. It requires the Cloudflare trace response to report warp=on.

### Reconnect WARP

POST /api/v1/reconnect

Disconnects and reconnects the WARP client, waits up to 60 seconds, and probes the egress IP again through the proxy. Reconnect requests are serialized and limited by a five-minute cooldown. A successful reconnect does not guarantee a new egress IP; the response explicitly reports whether the observed IP changed.

The API does not expose arbitrary shell commands or a generic proxy configuration endpoint.

## Home Assistant controls

The custom integration exposes these controls per Homematic IP config entry:

- **Use WARP proxy** switch. Off means direct Homematic IP Cloud traffic; On means proxy-only with no direct fallback.
- **Proxy duration** number. Default 60 minutes; 0 disables automatic expiry.
- When the switch is turned on with a non-zero duration, it automatically returns to direct mode when the timer expires. The remaining time and expiry timestamp are visible as sensors.
- **Reconnect WARP** button and diagnostics for WARP state, proxy health, egress IP, country, colo, latency, last reconnect, IP-change result, and cooldown.

These Home Assistant entities are implemented in the custom integration. Their runtime behaviour and timer recovery still require end-to-end HAOS testing.

## First start

1. In Cloudflare, create a Mesh node and copy its connector token. Do not use a normal Cloudflare API token or the local api_token here.
2. Review Cloudflare's terms of service.
3. Set accept_tos: true only after accepting the terms.
4. Set mesh_token to the Cloudflare Mesh connector token.
5. Generate a separate random api_token and set it in the app.
6. Start the app and inspect its logs. WARP must report Connected and the CloudflareWARP interface must exist before the proxy is started.
7. Confirm the management API reports a healthy proxied egress before enabling proxy mode in the integration.

The local API token is the same value configured in the integration options. The Mesh connector token is never entered into Home Assistant's integration options.

## Troubleshooting

- If connector registration fails, verify that the token belongs to a Mesh node in the same Cloudflare account and has not been revoked.
- If the app was previously registered with a different Cloudflare identity, back up the app first, then reset its WARP registration state before using a new connector token.
- If WARP does not connect, inspect the app logs and verify that /dev/net/tun and NET_ADMIN are available.
- If the proxy does not start, verify that the WARP interface exists and the local API token is at least 32 characters.
- If DNS fails, do not disable the DNS firewall rules as a workaround. Check whether WARP's local DNS stub is active.
- If status reports proxy_healthy: false, the app cannot confirm a WARP egress path. The proxy must remain fail-closed.
- If a reconnect keeps the same egress IP, this is expected behaviour for WARP and does not mean the reconnect failed.

## Privacy and security

The proxy is not a general-purpose open proxy. It requires authentication, accepts only CONNECT, restricts destinations and ports, and is not published on a host port. API tokens, Mesh connector tokens, WARP registration credentials, and full request URLs must never be logged or included in diagnostics.

The integration must use this proxy only for its own Homematic traffic. No global Home Assistant HTTP client, host route, or host DNS configuration may be changed.

## References

- [Run Cloudflare Mesh on Linux](https://developers.cloudflare.com/mesh/guides/run-mesh-on-linux/)
- [Cloudflare One Client stable releases](https://developers.cloudflare.com/cloudflare-one/team-and-resources/devices/cloudflare-one-client/download/)
- [Home Assistant App configuration](https://developers.home-assistant.io/docs/apps/reference/configuration/)
- [Home Assistant App security](https://developers.home-assistant.io/docs/apps/guides/security/)

## HAOS runtime smoke test

Run this from a terminal in the Home Assistant Core container or another container on the same Home Assistant app network after the gateway app has started. The script makes two independent checks: it reads the authenticated management status and opens a fresh HTTPS CONNECT tunnel through the proxy to Cloudflare's trace endpoint. Both must confirm a healthy WARP path.

Copy `apps/warp_gateway/scripts/haos_smoke_test.py` into that environment, or run it from a checkout that can resolve the gateway's internal app hostname. The default hostname is specific to this repository. Override both endpoints if your installation uses a different internal hostname.

```sh
read -rsp "Gateway api_token: " WARP_GATEWAY_TOKEN
echo
export WARP_GATEWAY_TOKEN
python3 haos_smoke_test.py
unset WARP_GATEWAY_TOKEN
```

The script never accepts the token as a command-line argument and does not print the token or raw API response. A successful result proves that the management API and a new CONNECT request work from the environment where the script ran. It does not by itself prove that all Home Assistant integration traffic, WebSockets, IPv6, DNS failover, or firewall kill-switch behaviour is correct. Run the test again after app restarts and during controlled WARP disconnect testing before treating the deployment as production-ready.
