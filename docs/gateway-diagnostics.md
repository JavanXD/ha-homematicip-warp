# WARP gateway controls and diagnostics

Status: design specification. This is not implemented yet.

## Home Assistant entities

The gateway should expose a small authenticated local API. The custom integration polls its read-only status endpoint and invokes only the explicitly supported reconnect action. Entities are created by the custom integration, not by changing Home Assistant's global network configuration.

### Controls

| Entity | Type | Behaviour |
|---|---|---|
| `button.warp_gateway_reconnect` | Button | Reconnect the WARP tunnel, then verify tunnel, proxy and egress health. |
| `switch.warp_gateway_enabled` | Switch (optional) | Enable/disable the dedicated gateway tunnel. Disabled by default only if the user chooses; disabling it makes Homematic IP unavailable in proxy-only mode. |

The reconnect button must not restart Home Assistant, the add-on container, or the Homematic integration. It should restart/reconnect only the WARP tunnel process. A configurable cooldown (for example 60 seconds) prevents repeated clicks and accidental reconnect loops.

A reconnect is successful when the tunnel is connected, the local proxy is accepting connections, and an egress probe through that proxy succeeds. A new public IP is not guaranteed. The result should distinguish “reconnected, same egress IP” from “reconnected, egress IP changed”.

## Diagnostic entities

| Entity | Type | Meaning |
|---|---|---|
| `binary_sensor.warp_gateway_connected` | Binary sensor | WARP tunnel reports connected. |
| `binary_sensor.warp_gateway_proxy_healthy` | Binary sensor | Local HTTP CONNECT proxy is accepting and completing a probe. |
| `sensor.warp_gateway_status` | Sensor | Connecting, connected, reconnecting, disconnected, or error. |
| `sensor.warp_gateway_egress_ipv4` | Sensor | Public IPv4 observed by a request sent through the WARP proxy. |
| `sensor.warp_gateway_egress_ipv6` | Sensor | Public IPv6 observed through the proxy, if available. |
| `sensor.warp_gateway_country` | Sensor | Country code reported by the Cloudflare trace endpoint. |
| `sensor.warp_gateway_colo` | Sensor | Cloudflare data-centre code (colo) reported by the trace endpoint. |
| `sensor.warp_gateway_warp_mode` | Sensor | WARP mode/trace result, where exposed by the provider. |
| `sensor.warp_gateway_proxy_latency` | Sensor | Time for a small health request through the proxy, in milliseconds. |
| `sensor.warp_gateway_uptime` | Sensor | Time since the current tunnel connection was established. |
| `sensor.warp_gateway_last_reconnect` | Timestamp sensor | Time of the last reconnect attempt. |
| `sensor.warp_gateway_last_reconnect_result` | Sensor | Outcome and concise error reason, without credentials or raw logs. |
| `sensor.warp_gateway_reconnect_count` | Sensor | Number of reconnect attempts since add-on start. |
| `sensor.warp_gateway_proxy_requests` | Sensor | Total requests/connections handled by the proxy, if safely measurable. |
| `sensor.warp_gateway_proxy_errors` | Sensor | Failed proxy requests/connections. |

The public egress IP is the address visible to remote services, not the tunnel interface's private address. Keep these concepts separate in names and attributes. IPv4 and IPv6 should be reported independently; do not infer one from the other.

Useful diagnostic attributes may include the last successful health-check timestamp, last error category, connection duration, proxy version, WARP client version, and upstream endpoint reachability. Do not expose private keys, registration tokens, account identifiers, authentication headers, or full request URLs.

## Gateway API contract

Initial local API proposal:

- `GET /api/v1/status`: read-only state, tunnel state, proxy health, egress probe result, latency, versions, timestamps and counters.
- `POST /api/v1/reconnect`: request a WARP tunnel reconnect. It returns an operation ID and accepted state; the integration observes completion via the status endpoint.

The API must be reachable only from the Home Assistant/add-on network. Require a per-installation secret, compare it in constant time, rate-limit reconnect requests, and never expose an arbitrary shell/command endpoint. Do not publish the management API on the host's public interfaces.

## Egress probe

Run a short request to Cloudflare's `/cdn-cgi/trace` endpoint through the dedicated proxy and parse only the required fields (such as `ip`, `loc`, `colo`, and `warp`). The probe itself must use the proxy explicitly. It must not use the Home Assistant global session or the host's default route.

A successful WARP CLI status alone is not sufficient: the proxy and an actual proxied egress request must also be checked. If the probe fails, report the gateway as unhealthy and preserve fail-closed behaviour for Homematic IP traffic.

## Operational and privacy requirements

- Reconnect only the WARP tunnel, never the host network or Home Assistant.
- Serialize reconnects and enforce a cooldown.
- Verify tunnel, proxy, and proxied egress after reconnect.
- Record whether the egress IP changed; never promise that it will.
- Do not automatically reconnect on every failed Homematic request. That could create loops and amplify cloud throttling.
- Keep diagnostics local. Public IP, country, data-centre, and connection history can reveal network information.
- Never fall back to a direct Homematic IP connection when proxy mode is enabled.
