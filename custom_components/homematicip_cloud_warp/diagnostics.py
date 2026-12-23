"""Diagnostics support for HomematicIP Cloud."""

import json
from typing import Any

from homematicip.base.helpers import handle_config

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from .const import (
    CONF_API_TOKEN,
    CONF_GATEWAY_HOST,
    CONF_PROXY_DURATION,
    CONF_PROXY_EXPIRES_AT,
    CONF_USE_WARP_PROXY,
)
from .hap import HomematicIPConfigEntry

TO_REDACT_CONFIG = {"city", "latitude", "longitude", "refreshToken"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, config_entry: HomematicIPConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    hap = config_entry.runtime_data
    json_state = await hap.home.download_configuration_async()
    anonymized = handle_config(json_state, anonymize=True)
    config = json.loads(anonymized)
    options = config_entry.options
    coordinator = hap.warp_coordinator
    gateway = coordinator.data if coordinator and coordinator.data else {}

    return {
        "websocket": hap.websocket_diagnostics(),
        "config": async_redact_data(config, TO_REDACT_CONFIG),
        "warp": {
            "selected": bool(options.get(CONF_USE_WARP_PROXY, False)),
            "gateway_host": options.get(CONF_GATEWAY_HOST),
            "api_token_configured": bool(options.get(CONF_API_TOKEN)),
            "proxy_duration_minutes": options.get(CONF_PROXY_DURATION),
            "proxy_expires_at": options.get(CONF_PROXY_EXPIRES_AT),
            "status": {
                key: gateway.get(key)
                for key in (
                    "warp_connected",
                    "proxy_listening",
                    "proxy_healthy",
                    "egress_ip",
                    "country",
                    "colo",
                    "latency_ms",
                    "checked_at",
                    "last_reconnect",
                    "last_reconnect_ip_changed",
                    "last_reconnect_success",
                    "reconnect_count",
                    "reconnect_cooldown_remaining",
                )
                if key in gateway
            },
        },
    }
