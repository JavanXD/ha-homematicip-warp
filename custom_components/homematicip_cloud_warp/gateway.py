"""Client and coordinator for the private WARP gateway management API."""

from __future__ import annotations

from datetime import timedelta
import ipaddress
import logging
import re
from typing import Any

import aiohttp

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from .const import DOMAIN

_HOST_LABEL = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")


def validate_gateway_host(value: str) -> str:
    """Validate a hostname or IP address without accepting a URL or path."""
    host = value.strip()
    if host.startswith("[") and host.endswith("]"):
        host = host[1:-1]
    if not host or len(host) > 253 or "%" in host:
        raise ValueError("Enter a hostname or IP address only")
    try:
        address = ipaddress.ip_address(host)
        return f"[{address.compressed}]" if address.version == 6 else str(address)
    except ValueError:
        pass
    host = host.rstrip(".")
    if any(char in host for char in "/:@?#%"):
        raise ValueError("Enter a hostname or IP address only")
    if not host or not all(
        _HOST_LABEL.fullmatch(label) for label in host.split(".")
    ):
        raise ValueError("Invalid gateway hostname")
    return host


class WarpGatewayCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Poll status and invoke the authenticated reconnect endpoint."""

    def __init__(
        self, hass: HomeAssistant, gateway_host: str, api_token: str
    ) -> None:
        self.gateway_host = validate_gateway_host(gateway_host)
        self.api_token = api_token
        self.api_url = f"http://{self.gateway_host}:8765"
        self.proxy_url = f"http://{self.gateway_host}:8080"
        self.session = async_get_clientsession(hass)
        super().__init__(
            hass,
            logger=logging.getLogger(__name__),
            name=f"{DOMAIN} WARP gateway",
            update_interval=timedelta(seconds=30),
        )

    @property
    def headers(self) -> dict[str, str]:
        """Return the management API authorization header."""
        return {"Authorization": f"Bearer {self.api_token}"}

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            async with self.session.get(
                f"{self.api_url}/api/v1/status",
                headers=self.headers,
                timeout=aiohttp.ClientTimeout(total=25),
                allow_redirects=False,
            ) as response:
                response.raise_for_status()
                data = await response.json()
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise UpdateFailed("WARP gateway status request failed") from err
        if not isinstance(data, dict):
            raise UpdateFailed("WARP gateway returned an invalid status payload")
        return data

    async def async_reconnect(self) -> dict[str, Any]:
        """Reconnect WARP and verify the egress path."""
        try:
            async with self.session.post(
                f"{self.api_url}/api/v1/reconnect",
                headers=self.headers,
                timeout=aiohttp.ClientTimeout(total=90),
                allow_redirects=False,
            ) as response:
                data = await response.json()
                if response.status == 429:
                    raise HomeAssistantError(
                        f"WARP reconnect cooldown: retry in {data.get('retry_after', 0)} seconds"
                    )
                response.raise_for_status()
        except HomeAssistantError:
            raise
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise HomeAssistantError("WARP reconnect request failed") from err
        await self.async_request_refresh()
        return data
