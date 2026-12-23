"""WARP proxy timer configuration number."""

import time

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    CONF_PROXY_DURATION,
    CONF_PROXY_EXPIRES_AT,
    CONF_USE_WARP_PROXY,
    DEFAULT_PROXY_DURATION,
)
from .hap import HomematicIPConfigEntry


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: HomematicIPConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up WARP timer configuration."""
    async_add_entities([WarpProxyDurationNumber(config_entry)])


class WarpProxyDurationNumber(NumberEntity):
    """Duration for automatic return to direct Homematic Cloud access."""

    _attr_has_entity_name = True
    _attr_translation_key = "warp_proxy_duration"
    _attr_icon = "mdi:timer-outline"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_min_value = 0
    _attr_native_max_value = 240
    _attr_native_step = 5
    _attr_native_unit_of_measurement = "min"
    _attr_mode = NumberMode.BOX

    def __init__(self, config_entry: HomematicIPConfigEntry) -> None:
        self._entry = config_entry
        self._attr_unique_id = f"{config_entry.entry_id}_warp_proxy_duration"

    @property
    def native_value(self) -> float:
        """Return the configured duration in minutes; zero means no auto-expiry."""
        return self._entry.options.get(
            CONF_PROXY_DURATION, DEFAULT_PROXY_DURATION
        )

    async def async_set_native_value(self, value: float) -> None:
        """Persist the duration and restart only this entry if its timer is active."""
        duration = int(value)
        if duration < 0 or duration > 240 or duration % 5:
            return
        options = dict(self._entry.options)
        options[CONF_PROXY_DURATION] = duration
        if options.get(CONF_USE_WARP_PROXY):
            if duration:
                options[CONF_PROXY_EXPIRES_AT] = time.time() + duration * 60
            else:
                options.pop(CONF_PROXY_EXPIRES_AT, None)
        self.hass.config_entries.async_update_entry(self._entry, options=options)
        if options.get(CONF_USE_WARP_PROXY):
            await self.hass.config_entries.async_reload(self._entry.entry_id)
        else:
            self.async_write_ha_state()
