FROM ghcr.io/home-assistant/base-debian:trixie

ARG BUILD_VERSION=0.2.0-alpha2
ARG BUILD_ARCH=amd64
ARG CLOUDFLARE_MESH_VERSION=2026.9.3927.0

LABEL \
  io.hass.version="${BUILD_VERSION}" \
  io.hass.type="app" \
  io.hass.arch="${BUILD_ARCH}"

ENV DEBIAN_FRONTEND=noninteractive
SHELL ["/bin/bash", "-o", "pipefail", "-c"]

# Debian security updates should flow through the current Trixie repositories.
# hadolint ignore=DL3008
RUN set -euxo pipefail; \
    apt-get update; \
    apt-get install -y --no-install-recommends \
      ca-certificates curl dbus gnupg iproute2 iptables passwd python3; \
    install -d -m 0755 /usr/share/keyrings; \
    curl -fsSL https://pkg.cloudflareclient.com/pubkey.gpg \
      | gpg --dearmor -o /usr/share/keyrings/cloudflare-warp-archive-keyring.gpg; \
    echo "deb [signed-by=/usr/share/keyrings/cloudflare-warp-archive-keyring.gpg] https://pkg.cloudflareclient.com/ trixie main" \
      > /etc/apt/sources.list.d/cloudflare-client.list; \
    apt-get update; \
    apt-get install -y --no-install-recommends "cloudflare-mesh=${CLOUDFLARE_MESH_VERSION}"; \
    groupadd --system --gid 10001 gateway; \
    useradd --system --uid 10001 --gid gateway --home-dir /nonexistent --shell /usr/sbin/nologin gateway; \
    rm -rf /var/lib/apt/lists/*

COPY gateway_proxy.py /app/gateway_proxy.py
COPY gateway_api.py /app/gateway_api.py
COPY dns_guard.py /app/dns_guard.py
COPY rootfs /

RUN chmod 0755 \
      /etc/s6-overlay/s6-rc.d/warp-gateway/run \
      /etc/s6-overlay/s6-rc.d/gateway-proxy/run \
      /etc/s6-overlay/s6-rc.d/gateway-api/run
