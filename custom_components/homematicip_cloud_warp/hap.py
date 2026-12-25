"""Access point for the HomematicIP Cloud integration."""

import asyncio
from collections.abc import Callable
import logging
import math
import time
from typing import Any

import httpx2
from homematicip.async_home import AsyncHome
from homematicip.auth import Auth
from homematicip.base.enums import EventType
from homematicip.connection.connection_context import ConnectionContextBuilder
from homematicip.connection.rest_connection import RestConnection
from homematicip.connection.throttling import throttle_cooldown_remaining
from homematicip.exceptions.connection_exceptions import (
    HmipAuthenticationError,
    HmipConnectionError,
    HmipThrottlingError,
)

import homeassistant
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.httpx_client import (
    create_async_httpx_client,
    get_async_client,
)

from .const import (
    CONF_API_TOKEN,
    CONF_GATEWAY_HOST,
    CONF_PROXY_EXPIRES_AT,
    CONF_USE_WARP_PROXY,
    DEFAULT_GATEWAY_HOST,
    DOMAIN,
    HMIPC_AUTHTOKEN,
    HMIPC_HAPID,
    HMIPC_NAME,
    HMIPC_PIN,
    PLATFORMS,
    SIGNAL_ARMING_BLOCKED,
    WARP_EGRESS_ID_PREFIX,
)
from .errors import HmipcConnectionError
from .gateway import WarpGatewayCoordinator, validate_gateway_host
from .proxy_transport import (
    WarpProxyAsyncHome,
    WarpProxyConnectionContext,
    supports_keyword_argument,
)

_LOGGER = logging.getLogger(__name__)

type HomematicIPConfigEntry = ConfigEntry[HomematicipHAP]


def _warp_egress_id(gateway_host: str) -> str:
    """Return a stable process-local ID for clients sharing this WARP gateway."""
    return f"{WARP_EGRESS_ID_PREFIX}:{gateway_host.lower()}"


def create_warp_httpx_client(
    hass: HomeAssistant, gateway_host: str, api_token: str
) -> httpx2.AsyncClient:
    """Create a dedicated Home Assistant-managed HTTPX client for WARP."""
    proxy = httpx2.Proxy(
        f"http://{gateway_host}:8080",
        auth=("warp", api_token),
    )
    return create_async_httpx_client(
        hass,
        auto_cleanup=False,
        proxy=proxy,
    )


async def build_context_async(
    hass: HomeAssistant,
    hapid: str | None,
    authtoken: str | None,
    client_session: httpx2.AsyncClient | None = None,
    proxy_context: bool = False,
    egress_id: str | None = None,
):
    """Build the connection context using the selected transport."""
    ssl_ctx = homeassistant.util.ssl.get_default_context()
    client_session = client_session or get_async_client(hass)
    selected_egress_id = egress_id
    if proxy_context:
        selected_egress_id = (
            selected_egress_id or f"{WARP_EGRESS_ID_PREFIX}:default"
        )
    else:
        selected_egress_id = None
    builder = ConnectionContextBuilder.build_context_async
    builder_kwargs = {
        "accesspoint_id": hapid,
        "auth_token": authtoken,
        "ssl_ctx": ssl_ctx,
        "httpx_client_session": client_session,
    }
    if supports_keyword_argument(builder, "egress_id"):
        builder_kwargs["egress_id"] = selected_egress_id
    context = await builder(**builder_kwargs)
    if proxy_context:
        context_values = dict(context.__dict__)
        context_values["egress_id"] = selected_egress_id
        context_values["httpx_client_session"] = client_session
        return WarpProxyConnectionContext(**context_values)
    return context


class HomematicipAuth:
    """Manages HomematicIP client registration."""

    auth: Auth
    client_id: str | None = None

    def __init__(self, hass: HomeAssistant, config: dict[str, str]) -> None:
        """Initialize HomematicIP Cloud client registration."""
        self.hass = hass
        self.config = config
        self._httpx_client: httpx2.AsyncClient | None = None
        self._owns_httpx_client = False
        self._proxy_context = False
        self._egress_id: str | None = None

    async def async_setup(self) -> bool:
        """Connect to HomematicIP for registration."""
        try:
            if self.config.get(CONF_USE_WARP_PROXY):
                gateway_host = validate_gateway_host(
                    self.config.get(CONF_GATEWAY_HOST, DEFAULT_GATEWAY_HOST)
                )
                api_token = self.config.get(CONF_API_TOKEN, "")
                if len(api_token) < 32:
                    return False
                self._httpx_client = create_warp_httpx_client(
                    self.hass, gateway_host, api_token
                )
                self._owns_httpx_client = True
                self._proxy_context = True
                self._egress_id = _warp_egress_id(gateway_host)
            self.auth = await self.get_auth(
                self.hass,
                self.config.get(HMIPC_HAPID),
                self.config.get(HMIPC_PIN),
                self._httpx_client,
                self._proxy_context,
                self._egress_id,
            )
        except (HmipcConnectionError, ValueError):
            await self.async_close()
            return False
        if self.auth is None:
            await self.async_close()
            return False
        return True

    async def async_close(self) -> None:
        """Close a proxy-bound registration client."""
        if self._owns_httpx_client and self._httpx_client is not None:
            await self._httpx_client.aclose()
        self._httpx_client = None
        self._owns_httpx_client = False

    async def async_checkbutton(self) -> bool:
        """Check blue butten has been pressed."""
        try:
            return await self.auth.is_request_acknowledged()
        except HmipConnectionError:
            return False

    async def async_register(self):
        """Register client at HomematicIP."""
        try:
            authtoken = await self.auth.request_auth_token()
            self.client_id = await self.auth.confirm_auth_token(authtoken)
        except HmipConnectionError:
            await self.async_close()
            return False
        await self.async_close()
        return authtoken

    async def get_auth(
        self,
        hass: HomeAssistant,
        hapid,
        pin,
        client_session: httpx2.AsyncClient | None = None,
        proxy_context: bool = False,
        egress_id: str | None = None,
    ):
        """Create a HomematicIP access point object."""
        client_session = client_session or get_async_client(hass)
        context = await build_context_async(
            hass, hapid, None, client_session, proxy_context, egress_id
        )
        connection = RestConnection(
            context,
            log_status_exceptions=False,
            httpx_client_session=client_session,
        )
        # hass.loop
        auth = Auth(connection, context.client_auth_token, hapid)

        try:
            auth.set_pin(pin)
            result = await auth.connection_request(hapid)
            _LOGGER.debug("Connection request result: %s", result)
        except HmipConnectionError:
            return None
        # a rejected SGTIN or PIN comes back as a failed result, not an exception
        if not result.success:
            return None
        return auth


class HomematicipHAP:
    """Manages HomematicIP HTTP and WebSocket connection."""

    home: AsyncHome

    def __init__(
        self, hass: HomeAssistant, config_entry: HomematicIPConfigEntry
    ) -> None:
        """Initialize HomematicIP Cloud connection."""
        self.hass = hass
        self.config_entry = config_entry

        self._ws_close_requested = False
        self._ws_connection_closed = asyncio.Event()
        self._get_state_task: asyncio.Task | None = None
        self.hmip_device_by_entity_id: dict[str, Any] = {}
        self.reset_connection_listener: Callable | None = None
        self.arming_blocked = False
        self._httpx_client: httpx2.AsyncClient | None = None
        self._owns_httpx_client = False
        self._use_warp_proxy = False
        self._egress_id: str | None = None
        self.warp_coordinator: WarpGatewayCoordinator | None = None
        self._proxy_timer_unsub: Callable[[], None] | None = None

    @callback
    def async_set_arming_blocked(self, blocked: bool) -> None:
        """Publish whether the last arming attempt was refused."""
        self.arming_blocked = blocked
        async_dispatcher_send(
            self.hass, SIGNAL_ARMING_BLOCKED.format(self.config_entry.entry_id)
        )

    async def async_setup(self, tries: int = 0) -> bool:
        """Initialize connection."""
        # The cloud throttles the public IP after a 429 and every request during the
        # block extends it, so a setup retry must not touch the cloud until it is over
        self._raise_if_throttled()
        try:
            self._async_configure_proxy_timer_state()
            await self._async_setup_transport()
        except Exception:
            await self._async_shutdown_transport()
            raise
        try:
            self.home = await self.get_hap(
                self.hass,
                self.config_entry.data.get(HMIPC_HAPID),
                self.config_entry.data.get(HMIPC_AUTHTOKEN),
                self.config_entry.data.get(HMIPC_NAME),
            )

        except HmipAuthenticationError as err:
            await self._async_shutdown_transport()
            raise ConfigEntryAuthFailed from err
        except HmipThrottlingError as err:
            await self._async_shutdown_transport()
            self._raise_if_throttled(err)
            raise ConfigEntryNotReady from err
        except HmipcConnectionError as err:
            await self._async_shutdown_transport()
            raise ConfigEntryNotReady from err
        except Exception as err:  # noqa: BLE001
            await self._async_shutdown_transport()
            _LOGGER.error("Error connecting with HomematicIP Cloud: %s", err)
            return False

        _LOGGER.debug(
            "Connected to HomematicIP with HAP %s", self.config_entry.unique_id
        )

        # Register the access point as a device before forwarding platforms so
        # child devices can resolve it as their via_device.
        self._async_register_access_point()

        try:
            await self.hass.config_entries.async_forward_entry_setups(
                self.config_entry, PLATFORMS
            )
        except Exception:
            try:
                await self.home.disable_events_async()
            finally:
                await self._async_shutdown_transport()
            raise
        self._async_schedule_proxy_expiry()

        return True

    def _async_configure_proxy_timer_state(self) -> None:
        """Expire a persisted temporary proxy mode after a Home Assistant restart."""
        options = dict(self.config_entry.options)
        expires_at = options.get(CONF_PROXY_EXPIRES_AT)
        if (
            options.get(CONF_USE_WARP_PROXY)
            and isinstance(expires_at, (int, float))
            and expires_at <= time.time()
        ):
            options[CONF_USE_WARP_PROXY] = False
            options.pop(CONF_PROXY_EXPIRES_AT, None)
            self.hass.config_entries.async_update_entry(
                self.config_entry, options=options
            )

    async def _async_setup_transport(self) -> None:
        """Prepare the dedicated WARP transport or the normal HA client."""
        options = self.config_entry.options
        self._use_warp_proxy = bool(options.get(CONF_USE_WARP_PROXY, False))
        gateway_host = validate_gateway_host(
            options.get(CONF_GATEWAY_HOST, DEFAULT_GATEWAY_HOST)
        )
        self._egress_id = (
            _warp_egress_id(gateway_host) if self._use_warp_proxy else None
        )
        api_token = options.get(CONF_API_TOKEN, "")
        if api_token:
            self.warp_coordinator = WarpGatewayCoordinator(
                self.hass, gateway_host, api_token
            )
            await self.warp_coordinator.async_refresh()

        if not self._use_warp_proxy:
            self._httpx_client = get_async_client(self.hass)
            return

        if len(api_token) < 32:
            raise ConfigEntryNotReady(
                "Configure a WARP gateway token with at least 32 characters"
            )
        if (
            self.warp_coordinator is None
            or not self.warp_coordinator.last_update_success
            or not self.warp_coordinator.data
            or not self.warp_coordinator.data.get("proxy_healthy")
        ):
            raise ConfigEntryNotReady(
                "WARP gateway is unavailable or its egress path is not healthy"
            )
        self._httpx_client = create_warp_httpx_client(
            self.hass, gateway_host, api_token
        )
        self._owns_httpx_client = True

    async def _async_close_httpx_client(self) -> None:
        """Close only the per-entry proxy client, never HA's shared client."""
        client = self._httpx_client if self._owns_httpx_client else None
        self._httpx_client = None
        self._owns_httpx_client = False
        if client is not None:
            await client.aclose()

    async def _async_shutdown_transport(self) -> None:
        """Release per-entry HTTP resources and stop the gateway poller."""
        try:
            await self._async_close_httpx_client()
        finally:
            coordinator = self.warp_coordinator
            self.warp_coordinator = None
            if coordinator is not None:
                await coordinator.async_shutdown()

    def _async_schedule_proxy_expiry(self) -> None:
        """Schedule automatic return to direct mode when the timer expires."""
        if self._proxy_timer_unsub is not None:
            self._proxy_timer_unsub()
            self._proxy_timer_unsub = None
        options = self.config_entry.options
        expires_at = options.get(CONF_PROXY_EXPIRES_AT)
        if (
            not options.get(CONF_USE_WARP_PROXY)
            or not isinstance(expires_at, (int, float))
        ):
            return
        self._proxy_timer_unsub = async_call_later(
            self.hass,
            max(0, expires_at - time.time()),
            self._async_proxy_timer_expired,
        )

    @callback
    def _async_proxy_timer_expired(self, _now) -> None:
        """Handle the temporary proxy timer."""
        self.hass.async_create_task(self._async_expire_proxy_mode())

    async def _async_expire_proxy_mode(self) -> None:
        """Persist direct mode and reload this config entry only."""
        options = dict(self.config_entry.options)
        expires_at = options.get(CONF_PROXY_EXPIRES_AT)
        if (
            not options.get(CONF_USE_WARP_PROXY)
            or not isinstance(expires_at, (int, float))
            or expires_at > time.time()
        ):
            return
        options[CONF_USE_WARP_PROXY] = False
        options.pop(CONF_PROXY_EXPIRES_AT, None)
        self.hass.config_entries.async_update_entry(
            self.config_entry, options=options
        )
        await self.hass.config_entries.async_reload(self.config_entry.entry_id)

    def _raise_if_throttled(self, cause: Exception | None = None) -> None:
        """Raise ConfigEntryNotReady while the cloud throttles this IP."""
        if not (remaining := throttle_cooldown_remaining()):
            return
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="cloud_throttled",
            translation_placeholders={"minutes": str(math.ceil(remaining / 60))},
            retry_after=remaining,
        ) from cause

    @callback
    def _async_register_access_point(self) -> None:
        """Register the access point as a device in the device registry."""
        home = self.home
        hapname = (
            home.label
            if home.label != self.config_entry.unique_id
            else f"Home-{home.label}"
        )
        dr.async_get(self.hass).async_get_or_create(
            config_entry_id=self.config_entry.entry_id,
            identifiers={(DOMAIN, home.id)},
            manufacturer="eQ-3",
            name=hapname,
        )

    @callback
    def async_update(self, *args, **kwargs) -> None:
        """Async update the home device.

        Triggered when the HMIP HOME_CHANGED event has fired.
        There are several occasions for this event to happen.
        1. We are interested to check whether the access point
        is still connected. If not, entity state changes cannot
        be forwarded to hass. So if access point is disconnected all devices
        are set to unavailable.
        2. We need to update home including devices and groups after a reconnect.
        3. We need to update home without devices and groups in all other cases.

        """
        if not self.home.connected:
            _LOGGER.error("HMIP access point has lost connection with the cloud")
            self._ws_connection_closed.set()
            self.set_all_to_unavailable()
        elif self._ws_connection_closed.is_set():
            _LOGGER.info("HMIP access point has reconnected to the cloud")
            _LOGGER.debug(
                "HMIP websocket diagnostics: %s",
                self._websocket_diagnostic_context(),
            )
            self._start_get_state_task()

    @callback
    def async_create_entity(self, *args, **kwargs) -> None:
        """Create an entity or a group."""
        is_device = EventType(kwargs["event_type"]) == EventType.DEVICE_ADDED
        self.hass.async_create_task(self.async_create_entity_lazy(is_device))

    async def async_create_entity_lazy(self, is_device=True) -> None:
        """Delay entity creation to allow the user to enter a device name."""
        if is_device:
            await asyncio.sleep(30)
        await self.hass.config_entries.async_reload(self.config_entry.entry_id)

    def websocket_diagnostics(self) -> dict[str, Any]:
        """Return websocket diagnostics dict (None values omitted)."""
        diagnostics = {
            "last_disconnect_reason": self.home.websocket_last_disconnect_reason(),
            "reconnect_attempts": self.home.websocket_reconnect_attempt_count(),
            "seconds_since_last_message": (
                self.home.websocket_seconds_since_last_message()
            ),
            "message_count": self.home.websocket_message_count(),
        }
        return {k: v for k, v in diagnostics.items() if v is not None}

    def _websocket_diagnostic_context(self) -> str:
        """Return a single-line summary of websocket diagnostics for logs."""
        diagnostics = self.websocket_diagnostics()
        if not diagnostics:
            return "no diagnostics available"
        return ", ".join(f"{k}={v!r}" for k, v in diagnostics.items())

    @callback
    def _start_get_state_task(self) -> None:
        """Cancel any in-flight reconnect refresh and start a new one."""
        if self._get_state_task is not None and not self._get_state_task.done():
            _LOGGER.debug(
                "Cancelling previous HomematicIP reconnect state refresh task"
            )
            self._get_state_task.cancel()

        self._get_state_task = self.hass.async_create_task(self._try_get_state())
        self._get_state_task.add_done_callback(self.get_state_finished)
        self._ws_connection_closed.clear()

    async def _try_get_state(self) -> None:
        """Refresh state after a websocket reconnect.

        Delegates the bounded websocket wait + retry-with-exponential-backoff
        to the homematicip library (``refresh_state_after_reconnect_async``),
        and only handles HA-specific concerns here:
        - on authentication failure, trigger reauth
        - clear the per-device ``unreach`` flag and signal entity updates
          (the workaround for core#160048)
        """
        try:
            await self.home.refresh_state_after_reconnect_async()
        except HmipAuthenticationError:
            _LOGGER.error(
                "Authentication error from HomematicIP Cloud, triggering reauth"
            )
            self.config_entry.async_start_reauth(self.hass)
            return
        self._post_state_refresh()

    async def _on_websocket_stale(self, severity: str, seconds_since: float) -> None:
        """Log a websocket-stale event surfaced by the library.

        The library polls staleness internally and fires this callback once
        per severity per stuck period; it re-arms when fresh messages arrive.
        We just translate severity to a log level.
        """
        log = _LOGGER.error if severity == "error" else _LOGGER.warning
        log(
            "HomematicIP websocket has not received a message for "
            "%.0f seconds while reporting connected",
            seconds_since,
        )
        _LOGGER.debug(
            "HMIP websocket diagnostics: %s",
            self._websocket_diagnostic_context(),
        )

    async def get_state(self) -> None:
        """Update HMIP state and tell Home Assistant."""
        await self.home.get_current_state_async()
        self._post_state_refresh()

    def _post_state_refresh(self) -> None:
        """Apply HA-specific post-processing after a state refresh.

        ``set_all_to_unavailable`` marked every device unreach=True on
        disconnect; ``get_current_state_async`` only clears that flag for
        devices whose state actually changed during the outage, so the rest
        stay stuck unavailable after reconnect. Force-clear for all devices.
        Trade-off: a device that is *genuinely* unreachable on the cloud
        side will briefly appear available until its next state push
        corrects it. That self-corrects, while the previous behaviour left
        entities stuck unavailable indefinitely (core #160048).
        """
        for device in self.home.devices:
            device.unreach = False
        self.update_all()

    def get_state_finished(self, future) -> None:
        """Execute when try_get_state coroutine has finished."""
        try:
            future.result()
        except asyncio.CancelledError:
            _LOGGER.debug("HomematicIP reconnect state refresh task was cancelled")
        except Exception as err:  # noqa: BLE001
            _LOGGER.error(
                "Error updating state after HMIP access point reconnect: %s", err
            )
        else:
            _LOGGER.info(
                "Updating state after HMIP access point"
                " reconnect finished successfully",
            )

    def set_all_to_unavailable(self) -> None:
        """Set all devices to unavailable and tell Home Assistant."""
        for device in self.home.devices:
            device.unreach = True
        self.update_all()

    def update_all(self) -> None:
        """Signal all devices to update their state."""
        for device in self.home.devices:
            device.fire_update_event()

    async def async_connect(self, home: AsyncHome) -> None:
        """Connect to HomematicIP Cloud Websocket."""
        await home.enable_events()

        home.set_on_connected_handler(self.ws_connected_handler)
        home.set_on_disconnected_handler(self.ws_disconnected_handler)
        home.set_on_reconnect_handler(self.ws_reconnected_handler)
        home.set_on_websocket_stale_handler(self._on_websocket_stale)

    async def async_reset(self) -> bool:
        """Close the websocket connection."""
        self._ws_close_requested = True
        if self._proxy_timer_unsub is not None:
            self._proxy_timer_unsub()
            self._proxy_timer_unsub = None
        if self._get_state_task is not None:
            self._get_state_task.cancel()
            self._get_state_task = None
        try:
            try:
                await self.home.disable_events_async()
                _LOGGER.debug("Closed connection to HomematicIP cloud server")
            finally:
                await self.hass.config_entries.async_unload_platforms(
                    self.config_entry, PLATFORMS
                )
        finally:
            await self._async_shutdown_transport()
            self.hmip_device_by_entity_id = {}
        return True

    @callback
    def shutdown(self, event) -> None:
        """Wrap the call to async_reset.

        Used as an argument to EventBus.async_listen_once.
        """
        self.hass.async_create_task(self.async_reset())
        _LOGGER.debug(
            "Reset connection to access point id %s", self.config_entry.unique_id
        )

    async def ws_connected_handler(self) -> None:
        """Handle websocket connected."""
        _LOGGER.info("Websocket connection to HomematicIP Cloud established")
        if self._ws_connection_closed.is_set():
            self._start_get_state_task()

    async def ws_disconnected_handler(self) -> None:
        """Handle websocket disconnection."""
        _LOGGER.warning("Websocket connection to HomematicIP Cloud closed")
        _LOGGER.debug(
            "HMIP websocket diagnostics: %s",
            self._websocket_diagnostic_context(),
        )
        self._ws_connection_closed.set()

    async def ws_reconnected_handler(self, reason: str) -> None:
        """Handle websocket reconnection."""
        _LOGGER.info(
            "Websocket connection to HomematicIP Cloud trying to reconnect due to "
            "reason: %s",
            reason,
        )
        _LOGGER.debug(
            "HMIP websocket diagnostics: %s",
            self._websocket_diagnostic_context(),
        )

        self._ws_connection_closed.set()

    async def get_hap(
        self,
        hass: HomeAssistant,
        hapid: str | None,
        authtoken: str | None,
        name: str | None,
    ) -> AsyncHome:
        """Create a HomematicIP access point object."""
        options = self.config_entry.options
        if self._use_warp_proxy:
            gateway_host = validate_gateway_host(
                options.get(CONF_GATEWAY_HOST, DEFAULT_GATEWAY_HOST)
            )
            home = WarpProxyAsyncHome(
                f"http://{gateway_host}:8080",
                options[CONF_API_TOKEN],
            )
        else:
            home = AsyncHome()

        home.name = name
        # Use the title of the config entry as title for the home.
        home.label = self.config_entry.title
        home.modelType = "HomematicIP Cloud Home"

        try:
            context = await build_context_async(
                hass,
                hapid,
                authtoken,
                self._httpx_client,
                self._use_warp_proxy,
                self._egress_id,
            )
            home.init_with_context(context, True, self._httpx_client)
            await home.get_current_state_async()
        except HmipAuthenticationError, HmipThrottlingError:
            raise
        except HmipConnectionError as err:
            raise HmipcConnectionError from err
        home.on_update(self.async_update)
        home.on_create(self.async_create_entity)

        await self.async_connect(home)

        return home
