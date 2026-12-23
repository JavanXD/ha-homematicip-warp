# ADR-0001: WARP egress isolation and proxy transport

- Status: proposed, pending Raspberry Pi 5 / Home Assistant OS proof of concept
- Date: 2026-12-23

## Context

The integration must send only its Homematic IP Cloud REST and WebSocket traffic through WARP. Home Assistant and every other add-on must retain their normal network path. The Homematic IP connection is event-driven and keeps a WebSocket open, so the proxy must support long-lived CONNECT tunnels.

## Rejected option: Cloudflare Local proxy mode

Cloudflare documents Local proxy mode as an application-selected HTTP/SOCKS proxy listening on loopback. It requires MASQUE over HTTP/3, does not support WireGuard, and has a hard 10-second request timeout. Cloudflare states that requests exceeding this limit are dropped.

That makes Local proxy mode unsuitable as the transport for a persistent Homematic IP WebSocket. A successful short REST probe would not prove that the long-lived WebSocket is reliable.

Source: https://developers.cloudflare.com/cloudflare-one/team-and-resources/devices/cloudflare-one-client/configure/modes/

## Proposed option: full WARP tunnel inside an isolated add-on network namespace

Run the Linux WARP client inside the dedicated add-on container, with the add-on retaining its own network namespace. Run a conventional HTTP CONNECT forward proxy in the same container. The proxy accepts connections from the Home Assistant add-on network, while its outbound sockets use the container's WARP-routed default path.

Key constraints:

1. Do not use host networking.
2. Do not modify the host routing table, host DNS, or Home Assistant's shared HTTP client.
3. Grant only the tunnel capabilities/devices required by the WARP client, initially expected to include `NET_ADMIN` and `/dev/net/tun`; validate exact requirements experimentally.
4. Preserve a direct route for the container's local add-on network so proxy replies to Home Assistant do not enter the WARP tunnel.
5. Bind the proxy only to the add-on network interface and restrict clients to the Home Assistant/Supervisor network.
6. Permit only required CONNECT destinations/ports where practical. Do not TLS-intercept Homematic IP traffic.
7. Test both REST and persistent WSS traffic through the proxy, including reconnects and multi-minute sessions.
8. Prove with packet/routing tests that only traffic originating from the proxy's outbound sockets leaves through WARP, and that host/other add-on traffic does not.

This design is not approved for release until the route isolation and ARM64 proof of concept pass.

## Client/package compatibility

Cloudflare's Linux package documentation lists ARM64/AArch64 support and Debian 12/13 support. It documents both the full `cloudflare-warp` package and a headless `cloudflare-mesh` package. The headless package is available from version 2026.9 onward. The consumer Linux WARP guide documents CLI registration with `warp-cli registration new`, connection with `warp-cli connect`, and verification using Cloudflare's trace endpoint.

The exact package and enrollment mode must be selected by a working test on the target Home Assistant OS architecture. Do not assume the headless Cloudflare One/Mesh package is interchangeable with consumer WARP registration.

Sources:
- https://developers.cloudflare.com/cloudflare-one/team-and-resources/devices/cloudflare-one-client/download/linux-package-repository/
- https://developers.cloudflare.com/warp-client/get-started/linux/

## Reconnect semantics

A reconnect action must operate only on the WARP client inside the add-on. It must not restart Home Assistant, reload the Homematic integration, or alter host networking. After reconnect, the gateway must independently verify:

1. WARP client state is connected.
2. The CONNECT proxy is accepting connections.
3. A request to `https://www.cloudflare.com/cdn-cgi/trace` through that proxy succeeds and reports `warp=on`.
4. The observed egress IP and trace metadata are updated.

A different egress IP is not guaranteed. Report whether it changed rather than treating a same-IP reconnect as a failure.

## Security and failure behaviour

- The proxy management API is separate from the CONNECT proxy.
- The management API uses a per-installation secret, constant-time comparison, strict request schemas, and reconnect rate limiting.
- Never expose arbitrary shell execution through the API.
- Never fall back to direct Homematic IP connections when proxy mode is enabled.
- Do not automatically reconnect on every integration/network error.
- Do not expose WARP registration tokens, private keys, auth headers, or raw request URLs in sensors/logs.

## Proof-of-concept acceptance criteria

- [ ] WARP client installs and runs on the target aarch64 Debian-based add-on image.
- [ ] Tunnel starts and recovers after add-on restart.
- [ ] Proxy CONNECT works for HTTPS.
- [ ] A persistent WebSocket survives beyond 10 seconds and reconnects cleanly.
- [ ] Proxy replies to HA use the local add-on route.
- [ ] WARP routes do not leak into the host or other add-ons.
- [ ] Proxy outage fails closed for Homematic IP.
- [ ] Reconnect does not restart Home Assistant or the integration.
