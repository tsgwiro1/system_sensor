# Home Assistant

Die Sensoren erscheinen über **MQTT-Discovery** von selbst. In Home Assistant
ist ausser der MQTT-Integration nichts einzurichten.

`<device>` steht in diesem Dokument für `deviceName` aus der `settings.yaml`,
kleingeschrieben und ohne Leerzeichen.

---

## Inhalt

- [Topics](#topics)
- [Das Gerät](#das-gerät)
- [Entitäten](#entitäten)
- [Wie die Entity-IDs entstehen](#wie-die-entity-ids-entstehen)
- [Bekannte Mängel](#bekannte-mängel)
- [Einen Sensor wieder entfernen](#einen-sensor-wieder-entfernen)

---

## Topics

```
homeassistant/sensor/<device>/<sensor>/config           je Sensor, retained
homeassistant/binary_sensor/<device>/power_status/config  retained
system-sensors/sensor/<device>/state                     alle update_interval Sekunden
system-sensors/sensor/<device>/availability              online / offline, retained
hass/status                                              abonniert
```

- **Discovery** wird beim Start gesendet und jedes Mal, wenn Home Assistant auf
  `hass/status` `online` meldet. Nach einem Neustart von Home Assistant ist das
  Gerät damit sofort wieder vollständig.
- **Messwerte** kommen gesammelt als **ein** JSON-Objekt. Jeder Sensor liest
  seinen Schlüssel daraus über ein `value_template`.
- **Verfügbarkeit:** Beim Verbinden `online`. Wird der Container angehalten
  oder reisst die Verbindung ab, steht dort `offline`, und alle Entitäten zeigen
  `unavailable`.

## Das Gerät

| Feld | Wert |
|---|---|
| Name | `<deviceName> Sensors` |
| Hersteller | `RPI` |
| Modell | `RPI <deviceName>` |
| Kennung | `<device>_sensor` |

## Entitäten

Jeder Sensor lässt sich unter `sensors:` in der `settings.yaml` mit `false`
abschalten. **Fehlt ein Schlüssel, ist der Sensor eingeschaltet.**

| Schlüssel | Name | Einheit, Klasse | Quelle |
|---|---|---|---|
| `temperature` | Temperature | °C, `temperature` | psutil, Fühler `cpu_thermal` |
| `clock_speed` | Clock Speed | MHz | psutil |
| `cpu_usage` | CPU Usage | % | psutil, Mittel seit der letzten Meldung |
| `load_1m`, `load_5m`, `load_15m` | Load 1m, 5m, 15m | – | `getloadavg` |
| `memory_use` | Memory Use | % | psutil |
| `swap_usage` | Swap Usage | % | psutil |
| `disk_use` | Disk Use | % | Dateisystem unter `/`, siehe [entscheidungen.md](entscheidungen.md#was-disk_use-misst) |
| `disk_use_<name>` | Disk Use `<Name>` | % | je Eintrag unter `external_drives` |
| `net_tx` | Network Upload | Kbps | alle Schnittstellen zusammen |
| `net_rx` | Network Download | Kbps | siehe [Bekannte Mängel](#bekannte-mängel) |
| `power_status` | Under Voltage | Binärsensor, `problem` | `rpi_bad_power` |
| `last_boot` | Last Boot | `timestamp` | psutil |
| `last_message` | Last Message | `timestamp` | Zeitpunkt der Meldung |
| `hostname` | Hostname | – | |
| `host_ip` | Host IP | – | Adresse der Standardroute |
| `host_os` | Host OS | – | `/etc/os-release` des Hosts |
| `host_arch` | Host Architecture | – | |
| `updates` | Updates | – | siehe [Bekannte Mängel](#bekannte-mängel) |
| `wifi_strength` | Wifi Strength | dBm, `signal_strength` | `/proc/net/wireless`, `wlan0` |
| `wifi_ssid` | Wifi SSID | – | `iwgetid wlan0` |
| `fan_rpm` | Fan Speed | rpm | hwmon `emc2305`, `emc2301` oder `pwmfan` |
| `bat_v` | Battery Voltage | V, `voltage` | INA219 |
| `bat_percent` | Battery | %, `battery` | aus der Spannung, siehe [entscheidungen.md](entscheidungen.md#akkustand-aus-der-spannung) |
| `bat_charge_curr` | Battery Current | mA, `current` | INA219 |
| `script_version` | Script Version | – | `__version__` in `sensors.py` |

Die Discovery sendet als Namen `<deviceName> <Name>`, bei `deviceName: keller`
also „keller Temperature". Home Assistant stellt den Gerätenamen noch einmal
davor – in der Oberfläche heisst die Entität dann „keller Sensors keller
Temperature".

Kein Sensor sendet `state_class`. Home Assistant führt für sie deshalb keine
Langzeitstatistik, nur die gewöhnliche Historie des Recorders.

## Wie die Entity-IDs entstehen

Home Assistant vergibt die Entity-ID **einmal**, beim ersten Empfang der
Discovery, und behält sie danach – auch wenn sich der Name später ändert. Die
Discovery gibt keine ID vor; Home Assistant leitet sie aus den Namen ab.

Das führt zu uneinheitlichen IDs, je nachdem, wann ein Sensor dazukam: Die
frühen heissen `sensor.<device>_temperature`, ein später hinzugefügter
`sensor.<device>_sensors_<device>_script_version`.

## Bekannte Mängel

| Sensor | Mangel |
|---|---|
| `net_rx` | Teilt sich den Zwischenspeicher mit `net_tx`. Da `net_tx` zuerst liest und den Zähler zurücksetzt, rechnet `net_rx` über wenige Mikrosekunden: fast immer `0.00`, dazwischen Ausreisser von über 1 Gbit/s. |
| `updates` | Fragt die apt-Datenbank **des Containers** ab, nicht die des Hosts. Deren Paketlisten werden beim Bau gelöscht – der Wert ist immer `0`. |
| `bat_charge_curr` | Negative Rohwerte werden mit 65535 statt 65536 umgerechnet, der Wert liegt um eine Stufe (0,15 mA) daneben. Drei Nachkommastellen täuschen eine Genauigkeit vor, die der Chip nicht hat, siehe [entscheidungen.md](entscheidungen.md#auflösung-des-akkustroms). |

## Einen Sensor wieder entfernen

Wird ein Sensor in der `settings.yaml` abgeschaltet, sendet das Programm für ihn
nichts mehr – **seine Discovery-Nachricht bleibt aber retained auf dem Broker**.
Home Assistant behält die Entität, und weil der Schlüssel in den Messwerten
fehlt, schreibt es bei jeder Meldung eine Warnung ins Log.

Entfernen lässt sie sich mit einer leeren retained Nachricht auf ihr
Discovery-Topic. In Home Assistant unter *Entwicklerwerkzeuge → Aktionen*:

```yaml
action: mqtt.publish
data:
  topic: homeassistant/sensor/<device>/<sensor>/config
  payload: ""
  retain: true
```

oder von einem Rechner mit den Mosquitto-Werkzeugen:

```bash
mosquitto_pub -h HOST -u USER -P PASS \
  -t homeassistant/sensor/<device>/<sensor>/config -r -n
```

Home Assistant entfernt die Entität darauf selbst.

> **Achtung bei `deviceName`:** Der Name geht in jede `unique_id` und in jedes
> Topic ein. Wird er nachträglich geändert, legt Home Assistant alle Entitäten
> neu an, und die alten bleiben zurück. Vorher die alten Discovery-Topics wie
> oben leeren.
