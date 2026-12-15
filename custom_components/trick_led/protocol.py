"""Protokoll-Hilfen für den Trick-0156 (reiner Code, kein Home Assistant nötig)."""

from __future__ import annotations

# Varianten des Helligkeitsbefehls. Welche zu deinem Controller passt,
# hast du beim Testen herausgefunden -> im Config-Flow / in den Optionen wählbar.
PROTOCOL_LABELS: dict[str, str] = {
    "r_56": "R-Kanal, Format 56 RR 00 00 00 F0 AA",
    "r_31": "R-Kanal, Format 31 RR 00 00 00 00 0F + Checksumme",
    "w_56": "W-Kanal, Format 56 00 00 00 WW 0F AA",
    "w_31": "W-Kanal, Format 31 00 00 00 WW 00 0F + Checksumme",
}

RAW_MIN = 1  # entspricht 0 % (Strip aus)
RAW_MAX = 253  # entspricht 100 %


def _with_checksum(data: bytes) -> bytes:
    return data + bytes([sum(data) & 0xFF])


def build_brightness_packet(variant: str, raw: int) -> bytes:
    """Baut den Helligkeitsbefehl für den Rohwert (1..253)."""
    raw = max(RAW_MIN, min(RAW_MAX, raw))
    if variant == "r_56":
        return bytes([0x56, raw, 0x00, 0x00, 0x00, 0xF0, 0xAA])
    if variant == "r_31":
        return _with_checksum(bytes([0x31, raw, 0x00, 0x00, 0x00, 0x00, 0x0F]))
    if variant == "w_56":
        return bytes([0x56, 0x00, 0x00, 0x00, raw, 0x0F, 0xAA])
    if variant == "w_31":
        return _with_checksum(bytes([0x31, 0x00, 0x00, 0x00, raw, 0x00, 0x0F]))
    raise ValueError(f"Unbekannte Protokollvariante: {variant}")


def ha_to_raw(brightness: int) -> int:
    """HA-Helligkeit (1..255) -> Rohwert (2..253)."""
    brightness = max(1, min(255, brightness))
    return max(RAW_MIN + 1, round(RAW_MIN + brightness * (RAW_MAX - RAW_MIN) / 255))


def raw_to_ha(raw: int) -> int:
    """Rohwert (1..253) -> HA-Helligkeit (0 = aus, sonst 1..255)."""
    if raw <= RAW_MIN:
        return 0
    return max(1, min(255, round((raw - RAW_MIN) * 255 / (RAW_MAX - RAW_MIN))))


def parse_status(data: bytes) -> tuple[bool, int] | None:
    """Wertet das 12-Byte-Statuspaket aus.

    Format: 66 E3 <power> 41 20 01 <helligkeit> 00 00 00 03 99
    Rückgabe: (ist_an, home_assistant_helligkeit) oder None.
    """
    if len(data) != 12 or data[0] != 0x66 or data[-1] != 0x99:
        return None
    power_on = data[2] == 0x23
    brightness = raw_to_ha(data[6])
    return (power_on and brightness > 0, brightness)
