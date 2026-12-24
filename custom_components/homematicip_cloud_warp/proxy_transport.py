"""Per-config-entry proxy transport adapters for homematicip 2.23.1.

The upstream library creates its own aiohttp WebSocket session and performs
recovery URL lookups without the injected HTTP client. These adapters ensure
both paths use the same dedicated WARP proxy client.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
import time
from dataclasses import dataclass

import aiohttp
import httpx2

from homematicip.connection import (
    ATTR_ACCESSPOINT_ID,
    ATTR_AUTH_TOKEN,
    ATTR_CLIENT_AUTH,
    THROTTLE_STATUS_CODE,
    get_ssl_verify,
)
from homematicip.connection.client_characteristics_builder import (
    ClientCharacteristicsBuilder,
)
from homematicip.connection.connection_context import ConnectionContext
from homematicip.connection.connection_url_resolver import ConnectionUrlResolver
from homematicip.connection import throttling as hmip_throttling
from homematicip.connection.websocket_handler import WebsocketHandler
from homematicip.async_home import AsyncHome

_LOGGER = logging.getLogger(__name__)


def supports_keyword_argument(callable_object, name: str) -> bool:
    """Check optional library API support without breaking older releases."""
    try:
        return name in inspect.signature(callable_object).parameters
    except (TypeError, ValueError):
        return False


@dataclass
class WarpProxyConnectionContext(ConnectionContext):
    """Connection context that reuses the proxy client for cloud relookup."""

    httpx_client_session: httpx2.AsyncClient | None = None
    egress_id: str | None = None

    async def relookup_urls_async(
        self,
        lookup_url: str = "https://lookup.homematic.com:48335/getHost",
    ) -> bool:
        """Resolve new cloud hosts using the same proxy-bound HTTP client."""
        characteristics = ClientCharacteristicsBuilder.get(self.accesspoint_id)
        resolver = ConnectionUrlResolver()
        lookup = resolver.lookup_urls_async
        kwargs = {}
        if supports_keyword_argument(lookup, "egress_id"):
            kwargs["egress_id"] = self.egress_id
        urls = await lookup(
            characteristics,
            lookup_url,
            self.enforce_ssl,
            self.ssl_ctx,
            self.httpx_client_session,
            **kwargs,
        )
        if urls == (self.rest_url, self.websocket_url):
            return False
        self.rest_url, self.websocket_url = urls
        return True


class WarpProxyWebsocketHandler(WebsocketHandler):
    """Upstream WebSocket handler with an explicit per-entry HTTP proxy."""

    def __init__(self, proxy_url: str, proxy_token: str) -> None:
        super().__init__()
        self._proxy_url = proxy_url
        self._proxy_headers = {
            "Proxy-Authorization": aiohttp.encode_basic_auth("warp", proxy_token)
        }

    async def _connect(self, context: ConnectionContext) -> None:
        """Reconnect the WebSocket through the configured CONNECT proxy."""
        backoff = self.INITIAL_BACKOFF
        coordinator_factory = getattr(
            hmip_throttling, "get_throttle_coordinator", None
        )
        coordinator = (
            coordinator_factory(getattr(context, "egress_id", None))
            if coordinator_factory is not None
            else None
        )
        while not self._stop_event.is_set():
            connected_at = None
            throttled = False
            try:
                if coordinator is not None:
                    await coordinator.wait_for_cooldown()
                    await coordinator.wait_for_request()
                if self._reconnect_attempt_count >= self.RELOOKUP_AFTER_ATTEMPTS:
                    await self._relookup_context(context)
                _LOGGER.info("Connect to Homematic IP WebSocket through WARP proxy")
                async with aiohttp.ClientSession() as session:
                    ws = await asyncio.wait_for(
                        session.ws_connect(
                            context.websocket_url,
                            headers={
                                ATTR_AUTH_TOKEN: context.auth_token,
                                ATTR_CLIENT_AUTH: context.client_auth_token,
                                ATTR_ACCESSPOINT_ID: context.accesspoint_id,
                            },
                            heartbeat=self.HEARTBEAT_INTERVAL,
                            ssl=get_ssl_verify(context.enforce_ssl, context.ssl_ctx),
                            proxy=self._proxy_url,
                            proxy_headers=self._proxy_headers,
                        ),
                        timeout=self.CONNECT_TIMEOUT,
                    )
                    async with ws:
                        self._ws = ws
                        connected_at = time.monotonic()
                        _LOGGER.info("Homematic IP WebSocket proxy tunnel established")
                        self._websocket_connected.set()
                        self._disconnect_notified = False
                        await self._call_handlers(self._on_connected_handler)
                        reason = await self._listen(ws)
            except TimeoutError:
                reason = f"Websocket connect timed out after {self.CONNECT_TIMEOUT}s"
            except aiohttp.WSServerHandshakeError as err:
                reason = f"Websocket handshake failed: {err}"
                throttled = err.status == THROTTLE_STATUS_CODE
                if throttled:
                    headers = getattr(err, "headers", None)
                    retry_after = headers.get("Retry-After") if headers else None
                    if coordinator is not None:
                        coordinator.record_throttled(retry_after)
                    else:
                        record = hmip_throttling.record_throttled
                        kwargs = {}
                        if supports_keyword_argument(record, "retry_after"):
                            kwargs["retry_after"] = retry_after
                        record(**kwargs)
            except Exception as err:  # noqa: BLE001
                reason = f"Websocket lost connection: {err}"
            finally:
                self._ws = None
                await self._cleanup()

            if self._stop_event.is_set():
                break
            if connected_at is not None:
                lifetime = time.monotonic() - connected_at
                reason = f"{reason} after {lifetime:.1f}s"
                if lifetime >= self.STABLE_CONNECTION_SECONDS:
                    backoff = self.INITIAL_BACKOFF
                    self._reconnect_attempt_count = 0
            if throttled:
                backoff = self.MAX_BACKOFF
            await self._handle_reconnect(f"{reason}. Retry in {backoff}s.")
            delay = (
                min(backoff, coordinator.cooldown_remaining())
                if throttled and coordinator is not None
                else backoff
            )
            await asyncio.sleep(delay)
            backoff = min(backoff * 2, self.MAX_BACKOFF)


class WarpProxyAsyncHome(AsyncHome):
    """AsyncHome that installs the WARP-aware WebSocket handler."""

    def __init__(self, proxy_url: str, proxy_token: str) -> None:
        super().__init__()
        self._warp_proxy_url = proxy_url
        self._warp_proxy_token = proxy_token

    async def enable_events(self, additional_message_handler=None) -> None:
        """Start the WARP-aware WebSocket client."""
        if self._websocket_client:
            if self._websocket_client.is_running():
                return
            await self._websocket_client.stop()

        self._websocket_client = WarpProxyWebsocketHandler(
            self._warp_proxy_url, self._warp_proxy_token
        )
        self._websocket_client.add_on_message_handler(self._ws_on_message)
        if additional_message_handler:
            self._websocket_client.add_on_message_handler(additional_message_handler)
        await self._websocket_client.start(self._connection_context)
