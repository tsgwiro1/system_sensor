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

---

## Topics

```
homeassistant/sensor/<device>/<sensor>/config             je Sensor, retained
homeassistant/binary_sensor/<device>/power_status/config  retained
system-sensors/sensor/<device>/state                      alle update_interval Sekunden
system-sensors/sensor/<device>/availability               online / offline, retained
hass/status                                               abonniert
```

- **Discovery** wird beim Start gesendet und jedes Mal, wenn Home Assistant auf
  `hass/status` `online` meldet. Nach einem Neustart von Home Assistant ist das
  Gerät damit sofort wieder vollständig.
- **Abgeschaltete Sensoren** erhalten dabei eine leere Nachricht auf ihr
  Discovery-Topic. Home Assistant entfernt die Entität darauf.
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

> ⚠️ **`deviceName` nach der Einrichtung nicht mehr ändern.** Der Name geht in
> jede `unique_id`, jede Entity-ID und jedes Topic ein. Home Assistant legt
> sonst alle Entitäten neu an, und die alten bleiben zurück.

## Entitäten

Jeder Sensor lässt sich unter `sensors:` in der `settings.yaml` mit `false`
abschalten; beim nächsten Start verschwindet er aus Home Assistant. Wird er
wieder eingeschaltet, legt Home Assistant ihn neu an – von Hand gesetzte
Einstellungen wie Name oder Icon sind dann weg. **Fehlt ein Schlüssel, ist der
Sensor eingeschaltet.**

Die Entity-ID gibt die Discovery vor, unabhängig vom Namen: `sensor.<device>_<ID>`,
beim Binärsensor `binary_sensor.<device>_<ID>`. Home Assistant übernimmt sie
beim ersten Anlegen; eine bestehende Entität behält ihre ID.

| Schlüssel | ID | Name | Einheit, Klasse | Quelle |
|---|---|---|---|---|
| `temperature` | `temperature` | Temperature | °C, `temperature` | Fühler `cpu_thermal` |
| `clock_speed` | `clock_speed` | Clock Speed | MHz | aktuelle Taktfrequenz |
| `cpu_usage` | `cpu_usage` | CPU Usage | % | Mittel seit der letzten Meldung |
| `load_1m`, `load_5m`, `load_15m` | wie Schlüssel | Load 1m, 5m, 15m | – | Systemlast |
| `memory_use` | `memory_use` | Memory Use | % | Arbeitsspeicher |
| `swap_usage` | `swap_usage` | Swap Usage | % | Auslagerungsspeicher |
| `disk_use` | `disk_use` | Disk Use | % | Systempartition, siehe [entscheidungen.md](entscheidungen.md#was-disk_use-und-disk_free-messen) |
| `disk_free` | `disk_free` | Disk Free | GiB, `data_size` | Systempartition |
| `disk_use_<name>` | `disk_use_<name>` | Disk Use `<Name>` | % | je Eintrag unter `external_drives` |
| `disk_free_<name>` | `disk_free_<name>` | Disk Free `<Name>` | GiB, `data_size` | je Eintrag unter `external_drives` |
| `power_status` | `under_voltage` | Under Voltage | Binärsensor, `problem` | Unterspannung am Netzteil |
| `last_boot` | `last_boot` | Last Boot | `timestamp` | Startzeitpunkt des Hosts |
| `last_message` | `last_message` | Last Message | `timestamp` | Zeitpunkt der Meldung |
| `hostname` | `hostname` | Hostname | – | |
| `host_ip` | `host_ip` | Host IP | – | Adresse der Standardroute |
| `host_os` | `host_os` | Host OS | – | Betriebssystem des Hosts |
| `host_arch` | `host_architecture` | Host Architecture | – | |
| `wifi_strength` | `wifi_strength` | Wifi Strength | dBm, `signal_strength` | `wlan0` |
| `wifi_ssid` | `wifi_ssid` | Wifi SSID | – | `wlan0` |
| `fan_rpm` | `fan_speed` | Fan Speed | rpm | Kernel-Treiber des Lüfterreglers |
| `bat_v` | `battery_voltage` | Battery Voltage | V, `voltage` | INA219 |
| `bat_percent` | `battery` | Battery | %, `battery` | aus der Spannung, siehe [entscheidungen.md](entscheidungen.md#genauigkeit-der-akkuwerte) |
| `bat_charge_curr` | `battery_current` | Battery Current | mA, `current` | INA219; positiv beim Entladen, negativ beim Laden |
| `script_version` | `script_version` | Script Version | – | Version dieses Projekts |

Temperatur und Akkustrom senden `state_class: measurement`; Home Assistant führt
für beide eine Langzeitstatistik. Alle übrigen Sensoren haben nur die
gewöhnliche Historie des Recorders.
