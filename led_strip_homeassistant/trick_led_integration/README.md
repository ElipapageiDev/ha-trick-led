# Trick LED (Trick-0156) – Home-Assistant-Integration

Steuert den warmweißen BLE-LED-Controller "Trick-0156" (Hersteller-App "Trick Lights")
über Home Assistant und einen ESP32 Bluetooth Proxy.

## Installation
1. Ordner `custom_components/trick_led` nach `/config/custom_components/trick_led` kopieren
   (Samba, SSH oder das "File editor"-Add-on).
2. Home Assistant komplett neu starten.
3. Trick Lights App am iPhone schließen (der Controller akzeptiert nur eine Verbindung).
4. Einstellungen -> Geräte & Dienste -> Integration hinzufügen -> "Trick LED".
   Der Controller sollte auch automatisch als "entdeckt" erscheinen.
5. Bei der Einrichtung die Protokollvariante wählen, die beim Test die Helligkeit geändert hat.
   Nachträglich änderbar unter Konfigurieren.

## Voraussetzungen
- ESPHome-Proxy mit `bluetooth_proxy: active: true` (aktive Verbindungen nötig).
- Der Strip muss im Empfangsbereich des Proxys sein.

## Debugging
In der `configuration.yaml`:

    logger:
      logs:
        custom_components.trick_led: debug

Dann siehst du jedes gesendete (TX) und empfangene (RX) Paket im Log.
