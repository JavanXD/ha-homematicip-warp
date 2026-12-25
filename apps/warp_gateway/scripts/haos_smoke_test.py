#!/usr/bin/env python3
"""Verify the WARP gateway from a Home Assistant OS/Core network namespace.

Secrets are read only from WARP_GATEWAY_TOKEN. They are never accepted as CLI
arguments and are never included in diagnostic output.
"""
from __future__ import annotations

import argparse
import base64
import http.client
import json
import os
import ssl
import sys
from urllib.parse import urlsplit


DEFAULT_API_URL = "http://d8576d56-homematicip-warp-gateway:8765"
DEFAULT_PROXY_URL = "http://d8576d56-homematicip-warp-gateway:8080"


def _endpoint(value: str, expected_scheme: str) -> tuple[str, int, str]:
    parsed = urlsplit(value)
    if (
        parsed.scheme != expected_scheme
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError(f"Expected a plain {expected_scheme} endpoint without credentials")
    default_port = 80 if expected_scheme == "http" else 443
    return parsed.hostname, parsed.port or default_port, parsed.path.rstrip("/")


def validate_status(status: dict) -> list[str]:
    """Return failed status assertions without exposing raw gateway diagnostics."""
    failures = []
    if status.get("warp_connected") is not True:
        failures.append("WARP tunnel is not connected")
    if status.get("proxy_listening") is not True:
        failures.append("CONNECT proxy is not listening")
    if status.get("proxy_healthy") is not True:
        failures.append("Gateway's own proxied egress health check failed")
    if status.get("warp_mode") != "on":
        failures.append("Gateway status does not confirm warp=on")
    if not status.get("egress_ip"):
        failures.append("Gateway status has no egress IP")
    return failures


def parse_trace(body: str) -> dict[str, str]:
    values = {}
    for line in body.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            if key in {"ip", "loc", "colo", "warp"}:
                values[key] = value
    return values


def fetch_status(api_url: str, token: str) -> dict:
    host, port, base_path = _endpoint(api_url, "http")
    connection = http.client.HTTPConnection(host, port, timeout=10)
    try:
        connection.request(
            "GET",
            f"{base_path}/api/v1/status",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/json",
                "Connection": "close",
            },
        )
        response = connection.getresponse()
        body = response.read(64 * 1024)
        if response.status != 200:
            raise RuntimeError(f"Gateway status endpoint returned HTTP {response.status}")
        payload = json.loads(body.decode("utf-8"))
        if not isinstance(payload, dict):
            raise RuntimeError("Gateway status endpoint returned an invalid JSON object")
        return payload
    finally:
        connection.close()


def probe_proxy(proxy_url: str, token: str) -> dict[str, str]:
    host, port, _ = _endpoint(proxy_url, "http")
    credentials = base64.b64encode(f"warp:{token}".encode("utf-8")).decode("ascii")
    connection = http.client.HTTPSConnection(
        host, port, timeout=20, context=ssl.create_default_context()
    )
    try:
        connection.set_tunnel(
            "www.cloudflare.com",
            443,
            headers={"Proxy-Authorization": f"Basic {credentials}"},
        )
        connection.request(
            "GET",
            "/cdn-cgi/trace",
            headers={"User-Agent": "ha-homematicip-warp-haos-smoke-test/1.0"},
        )
        response = connection.getresponse()
        body = response.read(8192).decode("utf-8", errors="replace")
        if response.status != 200:
            raise RuntimeError(f"Independent proxy probe returned HTTP {response.status}")
        values = parse_trace(body)
        if values.get("warp") != "on" or not values.get("ip"):
            raise RuntimeError("Independent proxy probe did not confirm warp=on")
        return values
    finally:
        connection.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-url", default=DEFAULT_API_URL)
    parser.add_argument("--proxy-url", default=DEFAULT_PROXY_URL)
    args = parser.parse_args()

    token = os.environ.get("WARP_GATEWAY_TOKEN", "")
    if len(token) < 32:
        print("FAIL: Set WARP_GATEWAY_TOKEN to the gateway's local API token (at least 32 characters).", file=sys.stderr)
        return 2

    try:
        status = fetch_status(args.api_url, token)
        failures = validate_status(status)
        if failures:
            for failure in failures:
                print(f"FAIL: {failure}", file=sys.stderr)
            return 1

        trace = probe_proxy(args.proxy_url, token)
        print("PASS: authenticated management API reports a connected, healthy WARP gateway.")
        print("PASS: independent HTTPS CONNECT request completed through the proxy with warp=on.")
        print(f"Egress: {trace.get('ip', 'unknown')} | Country: {trace.get('loc', 'unknown')} | Colo: {trace.get('colo', 'unknown')}")
        return 0
    except (OSError, ValueError, RuntimeError, http.client.HTTPException, ssl.SSLError, json.JSONDecodeError) as error:
        # Exception messages are deliberately restricted to transport/status details.
        print(f"FAIL: {type(error).__name__}: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
