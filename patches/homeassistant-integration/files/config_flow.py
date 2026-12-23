"""Config flow to configure the HomematicIP Cloud integration."""

from collections.abc import Mapping
import logging
import time
from typing import Any, override

import probatio

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import callback

from .const import (
    CONF_API_TOKEN,
    CONF_GATEWAY_HOST,
    CONF_PROXY_DURATION,
    CONF_PROXY_EXPIRES_AT,
    CONF_USE_WARP_PROXY,
    DEFAULT_GATEWAY_HOST,
    DEFAULT_PROXY_DURATION,
    DOMAIN,
    HMIPC_AUTHTOKEN,
    HMIPC_CLIENT_ID,
    HMIPC_HAPID,
    HMIPC_NAME,
    HMIPC_PIN,
)
from .gateway import validate_gateway_host
from .hap import HomematicipAuth

_LOGGER = logging.getLogger(__name__)


class HomematicipCloudFlowHandler(ConfigFlow, domain=DOMAIN):
    """Config flow for the HomematicIP Cloud integration."""

    VERSION = 2

    auth: HomematicipAuth

    def __init__(self) -> None:
        """Initialize HomematicIP Cloud config flow."""
        self._proxy_options: dict[str, Any] = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlowWithReload:
        """Return the integration options flow."""
        return HomematicipOptionsFlow()

    @override
    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle a flow initialized by the user."""
        return await self.async_step_init(user_input)

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle a flow start."""
        errors = {}

        if user_input is not None:
            user_input[HMIPC_HAPID] = user_input[HMIPC_HAPID].replace("-", "").upper()

            proxy_enabled = bool(user_input.get(CONF_USE_WARP_PROXY, False))
            try:
                gateway_host = validate_gateway_host(
                    user_input.get(CONF_GATEWAY_HOST, DEFAULT_GATEWAY_HOST)
                )
            except ValueError:
                errors["base"] = "invalid_gateway_config"
                gateway_host = DEFAULT_GATEWAY_HOST
            api_token = user_input.get(CONF_API_TOKEN) or ""
            duration = int(user_input.get(CONF_PROXY_DURATION, DEFAULT_PROXY_DURATION))
            if duration < 0 or duration > 240 or duration % 5:
                errors["base"] = "invalid_proxy_duration"
            if proxy_enabled and len(api_token) < 32:
                errors["base"] = "invalid_gateway_config"

            if errors:
                return self.async_show_form(
                    step_id="init",
                    data_schema=self._init_schema(user_input),
                    errors=errors,
                )

            self._proxy_options = {
                CONF_USE_WARP_PROXY: proxy_enabled,
                CONF_GATEWAY_HOST: gateway_host,
                CONF_PROXY_DURATION: duration,
            }
            if api_token:
                self._proxy_options[CONF_API_TOKEN] = api_token

            await self.async_set_unique_id(user_input[HMIPC_HAPID])
            self._abort_if_unique_id_configured()

            user_input.update(self._proxy_options)
            self.auth = HomematicipAuth(self.hass, user_input)
            connected = await self.auth.async_setup()
            if connected:
                _LOGGER.debug("Connection to HomematicIP Cloud established")
                return await self.async_step_link()

            _LOGGER.debug("Connection to HomematicIP Cloud failed")
            errors["base"] = "invalid_sgtin_or_pin"

        return self.async_show_form(
            step_id="init",
            data_schema=self._init_schema(user_input),
            errors=errors,
        )

    @staticmethod
    def _init_schema(defaults: dict[str, Any] | None = None):
        """Return the initial registration and optional WARP settings schema."""
        defaults = defaults or {}
        return probatio.Schema(
            {
                probatio.Required(HMIPC_HAPID): str,
                probatio.Optional(HMIPC_NAME): str,
                probatio.Optional(HMIPC_PIN): str,
                probatio.Optional(
                    CONF_USE_WARP_PROXY,
                    default=defaults.get(CONF_USE_WARP_PROXY, False),
                ): bool,
                probatio.Optional(
                    CONF_GATEWAY_HOST,
                    default=defaults.get(CONF_GATEWAY_HOST, DEFAULT_GATEWAY_HOST),
                ): str,
                probatio.Optional(
                    CONF_PROXY_DURATION,
                    default=defaults.get(CONF_PROXY_DURATION, DEFAULT_PROXY_DURATION),
                ): int,
                probatio.Optional(probatio.Secret(CONF_API_TOKEN)): str,
            }
        )

    async def async_step_link(self, user_input: None = None) -> ConfigFlowResult:
        """Attempt to link with the HomematicIP Cloud access point."""
        errors = {}

        pressed = await self.auth.async_checkbutton()
        if pressed:
            authtoken = await self.auth.async_register()
            if authtoken:
                _LOGGER.debug("Write config entry for HomematicIP Cloud")
                if self.source == "reauth":
                    return self.async_update_reload_and_abort(
                        self._get_reauth_entry(),
                        data_updates={
                            HMIPC_AUTHTOKEN: authtoken,
                            HMIPC_CLIENT_ID: self.auth.client_id,
                        },
                    )
                options = dict(self._proxy_options)
                if options.get(CONF_USE_WARP_PROXY):
                    duration = int(options.get(CONF_PROXY_DURATION, DEFAULT_PROXY_DURATION))
                    if duration > 0:
                        options[CONF_PROXY_EXPIRES_AT] = time.time() + duration * 60
                return self.async_create_entry(
                    title=self.auth.config[HMIPC_HAPID],
                    data={
                        HMIPC_HAPID: self.auth.config[HMIPC_HAPID],
                        HMIPC_AUTHTOKEN: authtoken,
                        HMIPC_NAME: self.auth.config.get(HMIPC_NAME),
                        HMIPC_CLIENT_ID: self.auth.client_id,
                    },
                    options=options,
                )
            if self.source == "reauth":
                errors["base"] = "connection_aborted"
            else:
                return self.async_abort(reason="connection_aborted")
        else:
            errors["base"] = "press_the_button"

        return self.async_show_form(step_id="link", errors=errors)

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Handle reauthentication when the auth token becomes invalid."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle reauth confirmation and start link process."""
        errors = {}
        reauth_entry = self._get_reauth_entry()

        if user_input is not None:
            config = {
                HMIPC_HAPID: reauth_entry.data[HMIPC_HAPID],
                HMIPC_PIN: user_input.get(HMIPC_PIN),
                HMIPC_NAME: reauth_entry.data.get(HMIPC_NAME),
                CONF_USE_WARP_PROXY: reauth_entry.options.get(CONF_USE_WARP_PROXY, False),
                CONF_GATEWAY_HOST: reauth_entry.options.get(CONF_GATEWAY_HOST, DEFAULT_GATEWAY_HOST),
                CONF_API_TOKEN: reauth_entry.options.get(CONF_API_TOKEN, ""),
            }
            self.auth = HomematicipAuth(self.hass, config)
            connected = await self.auth.async_setup()
            if connected:
                return await self.async_step_link()
            errors["base"] = "invalid_sgtin_or_pin"

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=probatio.Schema(
                {
                    probatio.Optional(HMIPC_PIN): str,
                }
            ),
            errors=errors,
        )

    async def async_step_import(self, import_data: dict[str, str]) -> ConfigFlowResult:
        """Import a new access point as a config entry."""
        hapid = import_data[HMIPC_HAPID].replace("-", "").upper()
        authtoken = import_data[HMIPC_AUTHTOKEN]
        name = import_data[HMIPC_NAME]

        await self.async_set_unique_id(hapid)
        self._abort_if_unique_id_configured()

        _LOGGER.debug("Imported authentication for %s", hapid)
        return self.async_create_entry(
            title=hapid,
            data={HMIPC_AUTHTOKEN: authtoken, HMIPC_HAPID: hapid, HMIPC_NAME: name},
        )



class HomematicipOptionsFlow(OptionsFlowWithReload):
    """Configure the WARP gateway and per-entry proxy behaviour."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage WARP proxy options."""
        entry = self.config_entry
        current = dict(entry.options)
        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                gateway_host = validate_gateway_host(
                    user_input.get(
                        CONF_GATEWAY_HOST,
                        current.get(CONF_GATEWAY_HOST, DEFAULT_GATEWAY_HOST),
                    )
                )
            except ValueError:
                gateway_host = current.get(CONF_GATEWAY_HOST, DEFAULT_GATEWAY_HOST)
                errors["base"] = "invalid_gateway_config"

            duration = int(
                user_input.get(
                    CONF_PROXY_DURATION,
                    current.get(CONF_PROXY_DURATION, DEFAULT_PROXY_DURATION),
                )
            )
            if duration < 0 or duration > 240 or duration % 5:
                errors["base"] = "invalid_proxy_duration"

            api_token = user_input.get(CONF_API_TOKEN) or current.get(CONF_API_TOKEN, "")
            proxy_enabled = bool(user_input.get(CONF_USE_WARP_PROXY, False))
            if proxy_enabled and len(api_token) < 32:
                errors["base"] = "invalid_gateway_config"

            if not errors:
                options = {
                    **current,
                    CONF_USE_WARP_PROXY: proxy_enabled,
                    CONF_GATEWAY_HOST: gateway_host,
                    CONF_PROXY_DURATION: duration,
                }
                if api_token:
                    options[CONF_API_TOKEN] = api_token
                if proxy_enabled and duration > 0:
                    options[CONF_PROXY_EXPIRES_AT] = time.time() + duration * 60
                else:
                    options.pop(CONF_PROXY_EXPIRES_AT, None)
                return self.async_create_entry(title="", data=options)

        schema_defaults = {
            **current,
            **(user_input or {}),
        }
        return self.async_show_form(
            step_id="init",
            data_schema=probatio.Schema(
                {
                    probatio.Optional(
                        CONF_USE_WARP_PROXY,
                        default=schema_defaults.get(CONF_USE_WARP_PROXY, False),
                    ): bool,
                    probatio.Optional(
                        CONF_GATEWAY_HOST,
                        default=schema_defaults.get(
                            CONF_GATEWAY_HOST, DEFAULT_GATEWAY_HOST
                        ),
                    ): str,
                    probatio.Optional(
                        CONF_PROXY_DURATION,
                        default=schema_defaults.get(
                            CONF_PROXY_DURATION, DEFAULT_PROXY_DURATION
                        ),
                    ): int,
                    probatio.Optional(probatio.Secret(CONF_API_TOKEN)): str,
                }
            ),
            errors=errors,
        )
