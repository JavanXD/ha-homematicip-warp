# WARP gateway add-on

**Experimental proof of concept. Not a usable proxy gateway yet. Do not configure the Homematic integration to use this add-on.**

This first increment only bootstraps the official Cloudflare Linux WARP client inside an isolated Home Assistant add-on container.

- Uses the Debian 13 Cloudflare package on ARM64/AArch64 and AMD64.
- Runs a private D-Bus instance and the WARP daemon under s6 supervision.
- Persists WARP registration state in the add-on's private `/data/warp` directory.
- Requires only `NET_ADMIN` and `/dev/net/tun`; it does not use host networking, host PID, host D-Bus, or full host access.
- Requires explicit acceptance of Cloudflare's terms via the `accept_tos` option.

The add-on currently exposes no ports, HTTP proxy, management API, reconnect button, or sensors. It is only a container/network-namespace proof of concept. The next increments must add and test a fail-closed CONNECT proxy, a protected management API, and route/firewall isolation before the integration can use it.

Cloudflare documents Linux ARM64 support and the CLI registration/connect flow:
https://developers.cloudflare.com/warp-client/get-started/linux/

Cloudflare's package repository documents Debian 13 support:
https://developers.cloudflare.com/cloudflare-one/team-and-resources/devices/cloudflare-one-client/download/linux-package-repository/
