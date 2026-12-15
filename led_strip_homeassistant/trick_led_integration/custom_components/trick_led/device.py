"""BLE-Verbindung zum Trick-0156."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

from bleak.exc import BleakError
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection

from homeassistant.components import bluetooth
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_call_later

from .const import (
    CHAR_NOTIFY,
    CHAR_WRITE,
    CMD_OFF,
    CMD_ON,
    CMD_STATUS,
    IDLE_DISCONNECT_SECONDS,
)
from .protocol import RAW_MIN, build_brightness_packet, ha_to_raw, parse_status

_LOGGER = logging.getLogger(__name__)


class TrickLedDevice:
    """Verwaltet Verbindung, Befehle und Status eines Trick-0156."""

    def __init__(
        self, hass: HomeAssistant, address: str, name: str, protocol: str
    ) -> None:
        self.hass = hass
        self.address = address
        self.name = name
        self.protocol = protocol

        self.is_on: bool | None = None
        self.brightness: int | None = None
        self._last_brightness = 255

        self._client: BleakClientWithServiceCache | None = None
        self._lock = asyncio.Lock()
        self._status_event = asyncio.Event()
        self._idle_cancel: CALLBACK_TYPE | None = None
        self._callbacks: list[Callable[[], None]] = []

    # ---------- Callbacks für Entities ----------

    @callback
    def register_callback(self, cb: Callable[[], None]) -> Callable[[], None]:
        self._callbacks.append(cb)

        def _remove() -> None:
            if cb in self._callbacks:
                self._callbacks.remove(cb)

        return _remove

    @callback
    def _fire(self) -> None:
        for cb in list(self._callbacks):
            cb()

    # ---------- Verbindung ----------

    def _ble_device(self):
        return bluetooth.async_ble_device_from_address(
            self.hass, self.address, connectable=True
        )

    @callback
    def _on_disconnect(self, _client) -> None:
        _LOGGER.debug("%s: Verbindung getrennt", self.address)
        self._client = None

    @callback
    def _on_notify(self, _sender, data: bytearray) -> None:
        _LOGGER.debug("%s: RX %s", self.address, bytes(data).hex(" "))
        parsed = parse_status(bytes(data))
        if parsed is None:
            return
        self.is_on, self.brightness = parsed
        if self.brightness:
            self._last_brightness = self.brightness
        self._status_event.set()
        self._fire()

    async def _ensure_connected(self) -> BleakClientWithServiceCache:
        if self._client is not None and self._client.is_connected:
            return self._client

        ble_device = self._ble_device()
        if ble_device is None:
            raise HomeAssistantError(
                f"Trick LED {self.address} ist von keinem Bluetooth-Adapter oder "
                "Proxy erreichbar"
            )

        client = await establish_connection(
            BleakClientWithServiceCache,
            ble_device,
            self.name,
            self._on_disconnect,
            ble_device_callback=self._ble_device,
        )
        try:
            await client.start_notify(CHAR_NOTIFY, self._on_notify)
        except Exception:
            await client.disconnect()
            raise
        self._client = client
        return client

    async def _disconnect(self) -> None:
        client, self._client = self._client, None
        if client is not None:
            try:
                await client.disconnect()
            except (BleakError, TimeoutError, OSError):
                pass

    @callback
    def _reset_idle(self) -> None:
        if self._idle_cancel is not None:
            self._idle_cancel()
        self._idle_cancel = async_call_later(
            self.hass, IDLE_DISCONNECT_SECONDS, self._async_idle_disconnect
        )

    async def _async_idle_disconnect(self, _now) -> None:
        self._idle_cancel = None
        async with self._lock:
            await self._disconnect()

    async def async_shutdown(self) -> None:
        if self._idle_cancel is not None:
            self._idle_cancel()
            self._idle_cancel = None
        async with self._lock:
            await self._disconnect()

    # ---------- Befehle ----------

    async def _write(self, client, data: bytes) -> None:
        _LOGGER.debug("%s: TX %s", self.address, data.hex(" "))
        await client.write_gatt_char(CHAR_WRITE, data, response=False)

    async def _query(self, client) -> None:
        self._status_event.clear()
        await self._write(client, CMD_STATUS)
        try:
            await asyncio.wait_for(self._status_event.wait(), timeout=5)
        except TimeoutError:
            _LOGGER.debug("%s: keine Statusantwort erhalten", self.address)

    async def _execute(
        self, action: Callable[[BleakClientWithServiceCache], Awaitable[None]]
    ) -> None:
        async with self._lock:
            try:
                client = await self._ensure_connected()
                await action(client)
            except (BleakError, TimeoutError, OSError) as err:
                await self._disconnect()
                raise HomeAssistantError(
                    f"Trick LED {self.address}: {err or type(err).__name__}"
                ) from err
            self._reset_idle()

    async def async_update(self) -> None:
        await self._execute(self._query)

    async def async_turn_on(self, brightness: int | None = None) -> None:
        async def _action(client) -> None:
            if not self.is_on:
                await self._write(client, CMD_ON)
                await asyncio.sleep(0.15)
                target = brightness if brightness is not None else self._last_brightness
                await self._write(
                    client, build_brightness_packet(self.protocol, ha_to_raw(target))
                )
            elif brightness is not None:
                await self._write(
                    client,
                    build_brightness_packet(self.protocol, ha_to_raw(brightness)),
                )
            await asyncio.sleep(0.3)
            await self._query(client)

        await self._execute(_action)

    async def async_turn_off(self) -> None:
        async def _action(client) -> None:
            await self._write(client, CMD_OFF)
            await asyncio.sleep(0.3)
            await self._query(client)
            if self.is_on:
                # Fallback: wie die App über Helligkeit 0 % ausschalten
                _LOGGER.debug("%s: CC 24 33 wirkungslos, nutze Helligkeit 0 %%", self.address)
                await self._write(
                    client, build_brightness_packet(self.protocol, RAW_MIN)
                )
                await asyncio.sleep(0.3)
                await self._query(client)

        await self._execute(_action)
