"""Konstanten für die Trick-LED-Integration."""

DOMAIN = "trick_led"

CONF_PROTOCOL = "protocol"

# GATT-Characteristics (aus dem Reverse Engineering)
CHAR_WRITE = "0000ffd9-0000-1000-8000-00805f9b34fb"
CHAR_NOTIFY = "0000ffd4-0000-1000-8000-00805f9b34fb"

# Bestätigte / sehr wahrscheinliche Befehle
CMD_ON = bytes.fromhex("CC 23 33")
CMD_OFF = bytes.fromhex("CC 24 33")
CMD_STATUS = bytes.fromhex("EF 01 77")

DEFAULT_PROTOCOL = "r_56"

# Bluetooth-Proxys haben nur wenige Verbindungsslots -> nach Inaktivität trennen
IDLE_DISCONNECT_SECONDS = 20
