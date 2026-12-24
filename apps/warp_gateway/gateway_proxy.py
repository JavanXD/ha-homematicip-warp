"""Authenticated, Homematic-only HTTP CONNECT proxy.

The process runs as the unprivileged gateway user. A separate root-owned
supervisor service installs an OUTPUT owner firewall rule that permits this
UID to reach public addresses only through CloudflareWARP.
"""
from __future__ import annotations
import asyncio
import base64
import hmac
import ipaddress
import logging
import socket
from urllib.parse import urlsplit

_LOGGER = logging.getLogger("warp_proxy")
TOKEN_FILE = "/run/gateway/api_token"
MAX_HEADER_BYTES = 16 * 1024
ALLOWED_SUFFIXES = (".homematic.com", ".homematic-ip.com")
ALLOWED_EXACT_HOSTS = {"homematic.com", "homematic-ip.com", "www.cloudflare.com"}
ALLOWED_PORTS = {443, 6969, 8888, 48335}

def load_token(path: str = TOKEN_FILE) -> str:
    with open(path, encoding="utf-8") as token_file:
        token = token_file.read().strip()
    if len(token) < 32:
        raise RuntimeError("Gateway API token must contain at least 32 characters")
    return token

def is_allowed_target(host: str, port: int) -> bool:
    normalized = host.rstrip(".").lower()
    if port not in ALLOWED_PORTS:
        return False
    if normalized == "www.cloudflare.com":
        return port == 443
    if normalized in {"homematic.com", "homematic-ip.com"}:
        return True
    if not any(normalized.endswith(suffix) for suffix in ALLOWED_SUFFIXES):
        return False
    try:
        ipaddress.ip_address(normalized)
    except ValueError:
        return True
    return False

def is_authorized(value: str | None, token: str) -> bool:
    if not value or not value.startswith("Basic "):
        return False
    try:
        decoded = base64.b64decode(value[6:], validate=True).decode("utf-8")
    except (ValueError, UnicodeDecodeError):
        return False
    return hmac.compare_digest(decoded, f"warp:{token}")

def parse_connect_target(authority: str) -> tuple[str, int] | None:
    if (
        not authority
        or authority != authority.strip()
        or any(ord(char) <= 32 or ord(char) == 127 or char in "/?#\\" for char in authority)
    ):
        return None
    try:
        parsed = urlsplit(f"//{authority}")
        host = parsed.hostname
        port = parsed.port
    except ValueError:
        return None
    if (
        not host
        or port is None
        or parsed.username
        or parsed.password
        or parsed.path
        or parsed.query
        or parsed.fragment
        or parsed.netloc != authority
    ):
        return None
    return (host, port) if is_allowed_target(host, port) else None

async def _open_public_target(host: str, port: int):
    loop = asyncio.get_running_loop()
    records = await loop.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    last_error: OSError | None = None
    for family, _socktype, _proto, _canonname, address in records:
        if not ipaddress.ip_address(address[0]).is_global:
            continue
        try:
            return await asyncio.wait_for(
                asyncio.open_connection(address[0], port, family=family),
                timeout=15,
            )
        except OSError as err:
            last_error = err
    raise OSError("No public destination address could be reached") from last_error

async def _pipe(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        while chunk := await reader.read(65536):
            writer.write(chunk)
            await writer.drain()
        try:
            writer.write_eof()
        except (AttributeError, OSError):
            pass
    except (ConnectionError, asyncio.CancelledError):
        raise

async def handle_client(reader, writer, token: str) -> None:
    upstream_writer = None
    tunnel_established = False
    try:
        request_line = await asyncio.wait_for(reader.readline(), timeout=10)
        if len(request_line) > 8192:
            raise ValueError("Request line too long")
        try:
            method, authority, version = request_line.decode("ascii").strip().split()
        except (UnicodeDecodeError, ValueError):
            method, authority, version = "", "", ""
        if version not in {"HTTP/1.0", "HTTP/1.1"}:
            raise ValueError("Unsupported HTTP version")
        headers = {}
        total = len(request_line)
        while True:
            line = await asyncio.wait_for(reader.readline(), timeout=10)
            total += len(line)
            if total > MAX_HEADER_BYTES:
                raise ValueError("Headers too large")
            if line in (b"\r\n", b"\n", b""):
                break
            if b":" not in line:
                raise ValueError("Malformed header")
            key, value = line.decode("latin-1").split(":", 1)
            headers[key.strip().lower()] = value.strip()
        if method != "CONNECT":
            writer.write(b"HTTP/1.1 405 Method Not Allowed\r\nConnection: close\r\n\r\n")
            await writer.drain()
            return
        if not is_authorized(headers.get("proxy-authorization"), token):
            writer.write(b"HTTP/1.1 407 Proxy Authentication Required\r\nProxy-Authenticate: Basic realm=\"Homematic WARP\"\r\nConnection: close\r\n\r\n")
            await writer.drain()
            return
        target = parse_connect_target(authority)
        if target is None:
            writer.write(b"HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n")
            await writer.drain()
            return
        host, port = target
        upstream_reader, upstream_writer = await asyncio.wait_for(
            _open_public_target(host, port), timeout=15
        )
        writer.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")
        await writer.drain()
        tunnel_established = True
        down = asyncio.create_task(_pipe(upstream_reader, writer))
        up = asyncio.create_task(_pipe(reader, upstream_writer))
        done, pending = await asyncio.wait({down, up}, return_when=asyncio.FIRST_COMPLETED)
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
        for task in done:
            task.result()
    except (asyncio.TimeoutError, OSError, ValueError) as err:
        _LOGGER.debug("CONNECT request rejected: %s", type(err).__name__)
        if not tunnel_established and not writer.is_closing():
            try:
                writer.write(b"HTTP/1.1 502 Bad Gateway\r\nConnection: close\r\n\r\n")
                await writer.drain()
            except OSError:
                pass
    finally:
        if upstream_writer is not None:
            upstream_writer.close()
            try:
                await upstream_writer.wait_closed()
            except OSError:
                pass
        writer.close()
        try:
            await writer.wait_closed()
        except OSError:
            pass

async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    token = load_token()
    server = await asyncio.start_server(
        lambda reader, writer: handle_client(reader, writer, token),
        host="0.0.0.0", port=8080, limit=MAX_HEADER_BYTES
    )
    _LOGGER.info("Homematic-only CONNECT proxy listening on internal port 8080")
    async with server:
        await server.serve_forever()

if __name__ == "__main__":
    asyncio.run(main())
