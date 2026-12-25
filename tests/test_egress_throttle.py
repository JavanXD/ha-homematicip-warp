"""Tests for WARP egress-scoped Homematic IP cloud throttling."""

import unittest
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, MagicMock, patch

from homematicip.exceptions.connection_exceptions import HmipConnectionError

import aiohttp

from homematicip.connection import throttling as hmip_throttling
from homematicip.connection.connection_context import (
    ConnectionContext,
    ConnectionContextBuilder,
)

from custom_components.homematicip_cloud_warp.hap import (
    HomematicipAuth,
    HomematicipHAP,
    _warp_egress_id,
    build_context_async,
)
from custom_components.homematicip_cloud_warp.proxy_transport import (
    WarpProxyConnectionContext,
    WarpProxyWebsocketHandler,
    supports_keyword_argument,
)
from custom_components.homematicip_cloud_warp.gateway import validate_gateway_host


class EgressContextTests(IsolatedAsyncioTestCase):
    async def test_warp_context_passes_egress_id_to_new_library_api(self):
        captured = {}
        context = ConnectionContext(accesspoint_id="access-point")

        async def fake_build_context_async(
            *,
            accesspoint_id,
            auth_token,
            ssl_ctx,
            httpx_client_session,
            egress_id=None,
        ):
            captured["egress_id"] = egress_id
            return context

        builder = MagicMock()
        builder.build_context_async = fake_build_context_async
        with (
            patch(
                "custom_components.homematicip_cloud_warp.hap.ConnectionContextBuilder",
                builder,
            ),
            patch(
                "custom_components.homematicip_cloud_warp.hap.homeassistant.util.ssl.get_default_context",
                return_value=None,
            ),
        ):
            result = await build_context_async(
                MagicMock(),
                "access-point",
                "auth-token",
                MagicMock(),
                True,
                "homematicip_cloud_warp:warp:gateway.example",
            )

        self.assertEqual(
            captured["egress_id"],
            "homematicip_cloud_warp:warp:gateway.example",
        )
        self.assertIsInstance(result, WarpProxyConnectionContext)
        self.assertEqual(result.egress_id, captured["egress_id"])

    async def test_direct_context_uses_default_coordinator(self):
        captured = {}
        context = ConnectionContext(accesspoint_id="access-point")

        async def fake_build_context_async(
            *,
            accesspoint_id,
            auth_token,
            ssl_ctx,
            httpx_client_session,
            egress_id=None,
        ):
            captured["egress_id"] = egress_id
            return context

        builder = MagicMock()
        builder.build_context_async = fake_build_context_async
        with (
            patch(
                "custom_components.homematicip_cloud_warp.hap.ConnectionContextBuilder",
                builder,
            ),
            patch(
                "custom_components.homematicip_cloud_warp.hap.homeassistant.util.ssl.get_default_context",
                return_value=None,
            ),
        ):
            result = await build_context_async(
                MagicMock(),
                "access-point",
                "auth-token",
                MagicMock(),
                False,
                "ignored-warp-egress",
            )

        self.assertIs(result, context)
        self.assertIsNone(captured["egress_id"])

    @unittest.skipUnless(
        supports_keyword_argument(
            ConnectionContextBuilder.build_context_async, "egress_id"
        ),
        "installed Homematic library does not expose egress_id",
    )
    async def test_real_library_builder_uses_warp_egress_id(self):
        lookup = AsyncMock(
            return_value=("https://rest.invalid", "wss://cloud.invalid/ws")
        )
        with (
            patch(
                "homematicip.connection.connection_context.ConnectionUrlResolver.lookup_urls_async",
                new=lookup,
            ),
            patch(
                "custom_components.homematicip_cloud_warp.hap.homeassistant.util.ssl.get_default_context",
                return_value=None,
            ),
        ):
            context = await build_context_async(
                MagicMock(),
                "access-point",
                "auth-token",
                MagicMock(),
                True,
                "homematicip_cloud_warp:warp:real-builder-test",
            )

        self.assertEqual(
            context.egress_id,
            "homematicip_cloud_warp:warp:real-builder-test",
        )
        self.assertEqual(lookup.await_args.args[-1], context.egress_id)

    async def test_warp_context_remains_compatible_with_old_library_api(self):
        context = ConnectionContext(accesspoint_id="access-point")

        async def old_build_context_async(
            *,
            accesspoint_id,
            auth_token,
            ssl_ctx,
            httpx_client_session,
        ):
            return context

        builder = MagicMock()
        builder.build_context_async = old_build_context_async
        with (
            patch(
                "custom_components.homematicip_cloud_warp.hap.ConnectionContextBuilder",
                builder,
            ),
            patch(
                "custom_components.homematicip_cloud_warp.hap.homeassistant.util.ssl.get_default_context",
                return_value=None,
            ),
        ):
            result = await build_context_async(
                MagicMock(),
                "access-point",
                "auth-token",
                MagicMock(),
                True,
                "homematicip_cloud_warp:warp:gateway.example",
            )

        self.assertIsInstance(result, WarpProxyConnectionContext)
        self.assertEqual(
            result.egress_id,
            "homematicip_cloud_warp:warp:gateway.example",
        )

    def test_gateway_host_produces_stable_egress_id(self):
        self.assertEqual(
            _warp_egress_id("Gateway.Example"),
            "homematicip_cloud_warp:warp:gateway.example",
        )

    async def test_proxy_relookup_passes_egress_id_to_new_library_api(self):
        context = WarpProxyConnectionContext(
            accesspoint_id="access-point",
            rest_url="https://old.invalid",
            websocket_url="wss://old.invalid/ws",
            egress_id="homematicip_cloud_warp:warp:gateway.example",
        )
        resolver = MagicMock()
        resolver.lookup_urls_async = AsyncMock(
            return_value=("https://new.invalid", "wss://new.invalid/ws")
        )
        with (
            patch(
                "custom_components.homematicip_cloud_warp.proxy_transport.ConnectionUrlResolver",
                return_value=resolver,
            ),
            patch(
                "custom_components.homematicip_cloud_warp.proxy_transport.ClientCharacteristicsBuilder.get",
                return_value=MagicMock(),
            ),
            patch(
                "custom_components.homematicip_cloud_warp.proxy_transport.supports_keyword_argument",
                return_value=True,
            ),
        ):
            changed = await context.relookup_urls_async()

        self.assertTrue(changed)
        self.assertEqual(context.rest_url, "https://new.invalid")
        self.assertEqual(context.websocket_url, "wss://new.invalid/ws")
        self.assertEqual(
            resolver.lookup_urls_async.await_args.kwargs["egress_id"],
            context.egress_id,
        )


class WarpWebsocketThrottleTests(IsolatedAsyncioTestCase):
    @unittest.skipUnless(
        hasattr(hmip_throttling, "get_throttle_coordinator"),
        "installed Homematic library does not expose egress coordinators",
    )
    async def test_real_library_coordinator_scopes_websocket_429_by_egress(self):
        egress_id = "homematicip_cloud_warp:warp:real-websocket-test"
        coordinator = hmip_throttling.get_throttle_coordinator(egress_id)
        coordinator.clear_throttled()
        request_info = MagicMock()
        handshake_error = aiohttp.WSServerHandshakeError(
            request_info,
            (),
            status=429,
            message="Too Many Requests",
            headers={"Retry-After": "42"},
        )

        class FakeSession:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *_args):
                return None

            async def ws_connect(self, *_args, **_kwargs):
                raise handshake_error

        handler = WarpProxyWebsocketHandler(
            "http://127.0.0.1:8080",
            "proxy-token",
        )
        context = WarpProxyConnectionContext(
            accesspoint_id="access-point",
            auth_token="auth-token",
            client_auth_token="client-token",
            websocket_url="wss://example.invalid/ws",
            egress_id=egress_id,
        )

        async def stop_after_reconnect(_reason):
            handler._stop_event.set()

        handler._handle_reconnect = AsyncMock(side_effect=stop_after_reconnect)
        try:
            with (
                patch(
                    "custom_components.homematicip_cloud_warp.proxy_transport.aiohttp.ClientSession",
                    return_value=FakeSession(),
                ),
                patch(
                    "custom_components.homematicip_cloud_warp.proxy_transport.asyncio.sleep",
                    new=AsyncMock(),
                ),
            ):
                await handler._connect(context)

            self.assertGreater(coordinator.cooldown_remaining(), 0)
            self.assertEqual(
                hmip_throttling.get_throttle_coordinator(
                    "homematicip_cloud_warp:direct:isolated-test"
                ).cooldown_remaining(),
                0.0,
            )
        finally:
            coordinator.clear_throttled()

    async def test_proxy_websocket_uses_egress_coordinator_and_retry_after(self):
        request_info = MagicMock()
        handshake_error = aiohttp.WSServerHandshakeError(
            request_info,
            (),
            status=429,
            message="Too Many Requests",
            headers={"Retry-After": "42"},
        )
        coordinator = MagicMock()
        coordinator.wait_for_cooldown = AsyncMock()
        coordinator.wait_for_request = AsyncMock()
        coordinator.record_throttled = MagicMock()
        coordinator.cooldown_remaining.return_value = 42.0

        class FakeSession:
            def __init__(self):
                self.ws_connect_kwargs = None

            async def __aenter__(self):
                return self

            async def __aexit__(self, *_args):
                return None

            async def ws_connect(self, *_args, **kwargs):
                self.ws_connect_kwargs = kwargs
                raise handshake_error

        handler = WarpProxyWebsocketHandler(
            "http://127.0.0.1:8080",
            "proxy-token",
        )
        fake_session = FakeSession()
        context = WarpProxyConnectionContext(
            accesspoint_id="access-point",
            auth_token="auth-token",
            client_auth_token="client-token",
            websocket_url="wss://example.invalid/ws",
            egress_id="homematicip_cloud_warp:warp:gateway.example",
        )

        async def stop_after_reconnect(_reason):
            handler._stop_event.set()

        handler._handle_reconnect = AsyncMock(side_effect=stop_after_reconnect)

        with (
            patch(
                "custom_components.homematicip_cloud_warp.proxy_transport.hmip_throttling.get_throttle_coordinator",
                return_value=coordinator,
                create=True,
            ),
            patch(
                "custom_components.homematicip_cloud_warp.proxy_transport.aiohttp.ClientSession",
                return_value=fake_session,
            ),
            patch(
                "custom_components.homematicip_cloud_warp.proxy_transport.asyncio.sleep",
                new=AsyncMock(),
            ) as sleep,
        ):
            await handler._connect(context)

        coordinator.wait_for_cooldown.assert_awaited_once()
        coordinator.wait_for_request.assert_awaited_once()
        coordinator.record_throttled.assert_called_once_with("42")
        sleep.assert_awaited_once_with(42.0)
        self.assertEqual(
            fake_session.ws_connect_kwargs["proxy_headers"]["Proxy-Authorization"],
            aiohttp.encode_basic_auth("warp", "proxy-token"),
        )
        self.assertNotIn("proxy_auth", fake_session.ws_connect_kwargs)


class RegistrationCleanupTests(IsolatedAsyncioTestCase):
    async def test_proxy_client_is_closed_when_registration_fails(self):
        client = MagicMock()
        client.aclose = AsyncMock()
        auth = object.__new__(HomematicipAuth)
        auth._httpx_client = client
        auth._owns_httpx_client = True
        auth.auth = MagicMock()
        auth.auth.request_auth_token = AsyncMock(
            side_effect=HmipConnectionError("registration request failed")
        )
        close_spy = AsyncMock(wraps=auth.async_close)
        auth.async_close = close_spy

        self.assertFalse(await auth.async_register())

        close_spy.assert_awaited_once()
        client.aclose.assert_awaited_once()
        self.assertIsNone(auth._httpx_client)
        self.assertFalse(auth._owns_httpx_client)


class TransportCleanupTests(IsolatedAsyncioTestCase):
    async def test_shutdown_closes_owned_client_and_stops_gateway_poller(self):
        hap = object.__new__(HomematicipHAP)
        client = MagicMock()
        client.aclose = AsyncMock()
        coordinator = MagicMock()
        coordinator.async_shutdown = AsyncMock()
        hap._httpx_client = client
        hap._owns_httpx_client = True
        hap.warp_coordinator = coordinator

        await hap._async_shutdown_transport()

        client.aclose.assert_awaited_once()
        coordinator.async_shutdown.assert_awaited_once()
        self.assertIsNone(hap._httpx_client)
        self.assertFalse(hap._owns_httpx_client)
        self.assertIsNone(hap.warp_coordinator)

        await hap._async_shutdown_transport()
        client.aclose.assert_awaited_once()
        coordinator.async_shutdown.assert_awaited_once()




    async def test_close_never_closes_home_assistant_shared_client(self):
        hap = object.__new__(HomematicipHAP)
        shared_client = MagicMock()
        shared_client.aclose = AsyncMock()
        hap._httpx_client = shared_client
        hap._owns_httpx_client = False

        await hap._async_close_httpx_client()

        shared_client.aclose.assert_not_awaited()
        self.assertIsNone(hap._httpx_client)
        self.assertFalse(hap._owns_httpx_client)

    async def test_reset_releases_transport_when_websocket_shutdown_fails(self):
        hap = object.__new__(HomematicipHAP)
        hap._ws_close_requested = False
        hap._proxy_timer_unsub = None
        hap._get_state_task = None
        hap.hass = MagicMock()
        hap.hass.config_entries.async_unload_platforms = AsyncMock()
        hap.config_entry = MagicMock()
        hap.home = MagicMock()
        hap.home.disable_events_async = AsyncMock(
            side_effect=RuntimeError("websocket shutdown failed")
        )
        client = MagicMock()
        client.aclose = AsyncMock()
        coordinator = MagicMock()
        coordinator.async_shutdown = AsyncMock()
        hap._httpx_client = client
        hap._owns_httpx_client = True
        hap.warp_coordinator = coordinator
        hap.hmip_device_by_entity_id = {"stale": object()}

        with self.assertRaisesRegex(RuntimeError, "websocket shutdown failed"):
            await hap.async_reset()

        hap.hass.config_entries.async_unload_platforms.assert_awaited_once()
        client.aclose.assert_awaited_once()
        coordinator.async_shutdown.assert_awaited_once()
        self.assertEqual(hap.hmip_device_by_entity_id, {})
        self.assertIsNone(hap.warp_coordinator)

    async def test_shutdown_stops_poller_even_if_client_close_fails(self):
        hap = object.__new__(HomematicipHAP)
        client = MagicMock()
        client.aclose = AsyncMock(side_effect=RuntimeError("close failed"))
        coordinator = MagicMock()
        coordinator.async_shutdown = AsyncMock()
        hap._httpx_client = client
        hap._owns_httpx_client = True
        hap.warp_coordinator = coordinator

        with self.assertRaisesRegex(RuntimeError, "close failed"):
            await hap._async_shutdown_transport()

        coordinator.async_shutdown.assert_awaited_once()
        self.assertIsNone(hap._httpx_client)
        self.assertFalse(hap._owns_httpx_client)
        self.assertIsNone(hap.warp_coordinator)

    async def test_platform_forward_failure_closes_websocket_and_transport(self):
        hap = object.__new__(HomematicipHAP)
        hap.hass = MagicMock()
        hap.hass.config_entries.async_forward_entry_setups = AsyncMock(
            side_effect=RuntimeError("platform setup failed")
        )
        hap.config_entry = MagicMock()
        hap.config_entry.data = {}
        hap.config_entry.options = {}
        hap._raise_if_throttled = MagicMock()
        hap._async_configure_proxy_timer_state = MagicMock()
        hap._async_setup_transport = AsyncMock()
        home = MagicMock()
        home.disable_events_async = AsyncMock()
        hap.get_hap = AsyncMock(return_value=home)
        hap._async_register_access_point = MagicMock()
        hap._proxy_timer_unsub = None
        client = MagicMock()
        client.aclose = AsyncMock()
        coordinator = MagicMock()
        coordinator.async_shutdown = AsyncMock()
        hap._httpx_client = client
        hap._owns_httpx_client = True
        hap.warp_coordinator = coordinator

        with self.assertRaisesRegex(RuntimeError, "platform setup failed"):
            await hap.async_setup()

        home.disable_events_async.assert_awaited_once()
        client.aclose.assert_awaited_once()
        coordinator.async_shutdown.assert_awaited_once()
        self.assertIsNone(hap.warp_coordinator)

    async def test_setup_failure_stops_gateway_poller(self):
        hap = object.__new__(HomematicipHAP)
        hap.hass = MagicMock()
        hap.config_entry = MagicMock()
        hap.config_entry.data = {}
        hap.config_entry.options = {}
        hap._raise_if_throttled = MagicMock()
        hap._async_configure_proxy_timer_state = MagicMock()
        hap._async_setup_transport = AsyncMock()
        hap.get_hap = AsyncMock(side_effect=RuntimeError("simulated cloud failure"))
        client = MagicMock()
        client.aclose = AsyncMock()
        coordinator = MagicMock()
        coordinator.async_shutdown = AsyncMock()
        hap._httpx_client = client
        hap._owns_httpx_client = True
        hap.warp_coordinator = coordinator

        self.assertFalse(await hap.async_setup())

        client.aclose.assert_awaited_once()
        coordinator.async_shutdown.assert_awaited_once()
        self.assertIsNone(hap.warp_coordinator)
        self.assertIsNone(hap._httpx_client)


class GatewayHostValidationTests(unittest.TestCase):
    def test_accepts_supervisor_app_hostname_and_ip_addresses(self):
        self.assertEqual(
            validate_gateway_host("d8576d56-homematicip-warp-gateway"),
            "d8576d56-homematicip-warp-gateway",
        )
        self.assertEqual(validate_gateway_host("192.0.2.10"), "192.0.2.10")
        self.assertEqual(validate_gateway_host("[2001:db8::1]"), "[2001:db8::1]")

    def test_rejects_urls_paths_and_invalid_dns_labels(self):
        for value in (
            "https://gateway.example",
            "gateway.example/path",
            "gateway_name.example",
            "-gateway.example",
            "gateway-.example",
            "gateway.example:8765",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_gateway_host(value)
if __name__ == "__main__":
    unittest.main()
