"""Authenticated local management API for the WARP gateway."""
from __future__ import annotations

import base64
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hmac
import http.client
import json
import logging
import os
from pathlib import Path
import re
import socket
import ssl
import subprocess
import threading
import time

TOKEN_FILE = Path("/run/gateway/api_token")
STATE_FILE = Path("/data/gateway-state.json")
PROXY_HOST, PROXY_PORT = "127.0.0.1", 8080
API_HOST, API_PORT = "0.0.0.0", 8765
RECONNECT_COOLDOWN = 300
PROBE_CACHE_SECONDS = 30
_LOGGER = logging.getLogger("warp_api")
_LOCK = threading.Lock()
_LAST_PROBE: dict = {}
_LAST_PROBE_AT = 0.0
_LAST_RECONNECT_AT = 0.0
_STATE: dict = {
    "reconnect_count": 0,
    "last_reconnect": None,
    "last_reconnect_ip_changed": None,
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_token() -> str:
    token = TOKEN_FILE.read_text(encoding="utf-8").strip()
    if len(token) < 32:
        raise RuntimeError("Gateway API token must contain at least 32 characters")
    return token


def _load_state() -> None:
    global _STATE, _LAST_RECONNECT_AT
    try:
        stored = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        if isinstance(stored, dict):
            _STATE.update(stored)
            last = _STATE.get("last_reconnect_epoch")
            if isinstance(last, (int, float)):
                _LAST_RECONNECT_AT = float(last)
    except (OSError, ValueError):
        pass


def _save_state() -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporary = STATE_FILE.with_suffix(".tmp")
    temporary.write_text(json.dumps(_STATE), encoding="utf-8")
    os.chmod(temporary, 0o600)
    temporary.replace(STATE_FILE)


def _warp_status() -> tuple[bool, str]:
    try:
        result = subprocess.run(
            ["warp-cli", "--accept-tos", "status"],
            check=False,
            capture_output=True,
            text=True,
            timeout=8,
        )
        output = (result.stdout + "\n" + result.stderr).strip()
    except (OSError, subprocess.TimeoutExpired):
        return False, "WARP status command failed"
    connected = result.returncode == 0 and bool(
        re.search(r"\bconnected\b", output, re.IGNORECASE)
    )
    return connected, output[-1000:]


def _proxy_listening() -> bool:
    try:
        with socket.create_connection((PROXY_HOST, PROXY_PORT), timeout=1):
            return True
    except OSError:
        return False


def _probe_egress(token: str) -> dict:
    credentials = base64.b64encode(f"warp:{token}".encode()).decode("ascii")
    connection = http.client.HTTPSConnection(
        PROXY_HOST, PROXY_PORT, timeout=15, context=ssl.create_default_context()
    )
    started = time.monotonic()
    try:
        connection.set_tunnel(
            "www.cloudflare.com",
            443,
            headers={"Proxy-Authorization": f"Basic {credentials}"},
        )
        connection.request(
            "GET",
            "/cdn-cgi/trace",
            headers={"User-Agent": "ha-homematicip-warp/0.2"},
        )
        response = connection.getresponse()
        if response.status != 200:
            raise OSError(f"Egress probe returned HTTP {response.status}")
        body = response.read(8192).decode("utf-8", errors="replace")
        values = {}
        for line in body.splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                if key in {"ip", "loc", "colo", "warp", "gateway"}:
                    values[key] = value
        if values.get("warp") != "on" or not values.get("ip"):
            raise OSError("Cloudflare trace did not confirm WARP egress")
        return {
            "healthy": True,
            "egress_ip": values.get("ip"),
            "country": values.get("loc"),
            "colo": values.get("colo"),
            "warp_mode": values.get("warp"),
            "latency_ms": round((time.monotonic() - started) * 1000, 1),
            "checked_at": _utc_now(),
        }
    finally:
        connection.close()


def _get_probe(token: str, force: bool = False) -> dict:
    global _LAST_PROBE, _LAST_PROBE_AT
    if (
        not force
        and _LAST_PROBE
        and time.monotonic() - _LAST_PROBE_AT < PROBE_CACHE_SECONDS
    ):
        return dict(_LAST_PROBE)
    try:
        _LAST_PROBE = _probe_egress(token)
    except (OSError, http.client.HTTPException, ssl.SSLError) as err:
        _LAST_PROBE = {
            "healthy": False,
            "error": str(err)[:240],
            "checked_at": _utc_now(),
        }
    _LAST_PROBE_AT = time.monotonic()
    return dict(_LAST_PROBE)


def _reconnect(token: str) -> tuple[int, dict]:
    global _LAST_RECONNECT_AT
    with _LOCK:
        remaining = RECONNECT_COOLDOWN - (time.time() - _LAST_RECONNECT_AT)
        if remaining > 0:
            return 429, {"error": "cooldown", "retry_after": int(remaining) + 1}

        _LAST_RECONNECT_AT = time.time()
        _STATE["last_reconnect_attempt"] = _utc_now()
        _STATE["last_reconnect_epoch"] = _LAST_RECONNECT_AT
        _save_state()

        previous = _get_probe(token).get("egress_ip")
        try:
            disconnect = subprocess.run(
                ["warp-cli", "--accept-tos", "disconnect"],
                check=False,
                capture_output=True,
                text=True,
                timeout=15,
            )
            if disconnect.returncode != 0:
                return 502, {"error": "WARP disconnect command failed"}

            connect = subprocess.run(
                ["warp-cli", "--accept-tos", "connect"],
                check=False,
                capture_output=True,
                text=True,
                timeout=20,
            )
            if connect.returncode != 0:
                return 502, {"error": "WARP connect command failed"}
        except (OSError, subprocess.TimeoutExpired):
            return 502, {"error": "WARP reconnect command failed or timed out"}

        deadline = time.monotonic() + 60
        connected = False
        while time.monotonic() < deadline:
            connected, _ = _warp_status()
            if connected:
                break
            time.sleep(2)
        if not connected:
            return 504, {"error": "WARP did not reconnect within 60 seconds"}

        probe = _get_probe(token, force=True)
        changed = bool(
            previous and probe.get("egress_ip") and previous != probe["egress_ip"]
        )
        _STATE["reconnect_count"] = int(_STATE.get("reconnect_count", 0)) + 1
        _STATE["last_reconnect"] = _utc_now()
        _STATE["last_reconnect_ip_changed"] = changed
        _STATE["last_reconnect_previous_ip"] = previous
        _STATE["last_reconnect_egress_ip"] = probe.get("egress_ip")
        _STATE["last_reconnect_success"] = bool(probe.get("healthy"))
        _save_state()
        return 200, {
            "connected": True,
            "egress_healthy": bool(probe.get("healthy")),
            "egress_ip": probe.get("egress_ip"),
            "ip_changed": changed,
            "last_reconnect": _STATE["last_reconnect"],
        }


class Handler(BaseHTTPRequestHandler):
    """Minimal JSON API with bearer-token authentication."""

    server_version = "HomematicWARP/0.2"

    def log_message(self, fmt, *args):
        _LOGGER.info("management API %s", fmt % args)

    def _authorized(self) -> bool:
        value = self.headers.get("Authorization", "")
        if not value.startswith("Bearer "):
            return False
        try:
            supplied = value[7:].encode()
            expected = _load_token().encode()
        except (OSError, RuntimeError):
            return False
        return hmac.compare_digest(supplied, expected)

    def _send(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, separators=(",", ":")).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path != "/api/v1/status":
            self._send(404, {"error": "not_found"})
            return
        if not self._authorized():
            self._send(401, {"error": "unauthorized"})
            return
        token = _load_token()
        connected, status_text = _warp_status()
        proxy_listening = _proxy_listening()
        if not proxy_listening:
            probe = {"healthy": False, "error": "Proxy listener unavailable"}
        elif not connected:
            probe = {"healthy": False, "error": "WARP tunnel is disconnected"}
        else:
            probe = _get_probe(token)
        cooldown = max(
            0, int(RECONNECT_COOLDOWN - (time.time() - _LAST_RECONNECT_AT))
        )
        self._send(
            200,
            {
                "warp_connected": connected,
                "proxy_listening": proxy_listening,
                "proxy_healthy": bool(probe.get("healthy")),
                "warp_status": status_text,
                **probe,
                **_STATE,
                "reconnect_cooldown_remaining": cooldown,
            },
        )

    def do_POST(self):
        if self.path != "/api/v1/reconnect":
            self._send(404, {"error": "not_found"})
            return
        if not self._authorized():
            self._send(401, {"error": "unauthorized"})
            return
        status, payload = _reconnect(_load_token())
        self._send(status, payload)


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    _load_state()
    _load_token()
    server = ThreadingHTTPServer((API_HOST, API_PORT), Handler)
    server.daemon_threads = True
    _LOGGER.info(
        "Private WARP management API listening on internal port %s", API_PORT
    )
    server.serve_forever()


if __name__ == "__main__":
    main()
