"""Light-Entity für den Trick-0156."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.components.light import ATTR_BRIGHTNESS, ColorMode, LightEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .device import TrickLedDevice

_LOGGER = logging.getLogger(__name__)

SCAN_INTERVAL = timedelta(seconds=60)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    device: TrickLedDevice = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([TrickLedLight(device, entry.title)], update_before_add=True)


class TrickLedLight(LightEntity):
    """Warmweißer LED-Strip mit Helligkeitssteuerung."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_should_poll = True
    _attr_color_mode = ColorMode.BRIGHTNESS
    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}

    def __init__(self, device: TrickLedDevice, title: str) -> None:
        self._device = device
        self._attr_unique_id = device.address
        self._attr_available = True
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device.address)},
            connections={(dr.CONNECTION_BLUETOOTH, device.address)},
            name=title,
            manufacturer="Trick",
            model="Trick-0156",
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._device.register_callback(self._handle_update))

    def _handle_update(self) -> None:
        self._attr_available = True
        self.async_write_ha_state()

    @property
    def is_on(self) -> bool | None:
        return self._device.is_on

    @property
    def brightness(self) -> int | None:
        return self._device.brightness

    async def async_update(self) -> None:
        try:
            await self._device.async_update()
        except HomeAssistantError as err:
            _LOGGER.debug("Update fehlgeschlagen: %s", err)
            self._attr_available = False
        else:
            self._attr_available = True

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._device.async_turn_on(kwargs.get(ATTR_BRIGHTNESS))
        self._attr_available = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._device.async_turn_off()
        self._attr_available = True
        self.async_write_ha_state()
