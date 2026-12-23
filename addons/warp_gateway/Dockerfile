FROM ghcr.io/home-assistant/base-debian:trixie

ARG BUILD_ARCH

ENV DEBIAN_FRONTEND=noninteractive

RUN set -eux; \
    apt-get update; \
    apt-get install -y --no-install-recommends \
      ca-certificates \
      curl \
      dbus \
      gnupg \
      iproute2 \
      iptables; \
    install -d -m 0755 /usr/share/keyrings; \
    curl -fsSL https://pkg.cloudflareclient.com/pubkey.gpg \
      | gpg --dearmor -o /usr/share/keyrings/cloudflare-warp-archive-keyring.gpg; \
    echo "deb [signed-by=/usr/share/keyrings/cloudflare-warp-archive-keyring.gpg] https://pkg.cloudflareclient.com/ trixie main" \
      > /etc/apt/sources.list.d/cloudflare-client.list; \
    apt-get update; \
    apt-get install -y --no-install-recommends cloudflare-warp; \
    rm -rf /var/lib/apt/lists/*

COPY rootfs /

RUN chmod 0755 /etc/s6-overlay/s6-rc.d/warp-gateway/run
