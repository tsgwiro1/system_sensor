# system_sensor 🌡️

![Version](https://img.shields.io/badge/version-v0.9-blue.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)
![Platform](https://img.shields.io/badge/platform-Raspberry%20Pi%20CM4-lightgrey.svg)

> Meldet Temperatur, Last, Speicher, Lüfter und Akkupufferung eines Raspberry Pi
> Compute Module 4 auf dem Waveshare CM4-POE-UPS-BASE per MQTT an Home
> Assistant – als Container, der sich selbst als Gerät anmeldet.

---

## 📖 Inhalt

- [Das Problem](#-das-problem)
- [Die Lösung](#-die-lösung)
- [Was es leistet – und was nicht](#-was-es-leistet--und-was-nicht)
- [Aufbau](#-aufbau)
- [Schnellstart](#-schnellstart)
- [Die Sensoren](#-die-sensoren)
- [Dokumentation](#-dokumentation)
- [Herkunft](#-herkunft)
- [Gemessene Werte](#-gemessene-werte)
- [Haftung](#-haftung)
- [Lizenz](#-lizenz)

---

## 🚨 Das Problem

Ein CM4 als kleiner Server – für Backups, Dateifreigaben, ein paar Container –
steht meist dort, wo man nicht hinschaut. Ob er zu heiss wird, ob die Platte
vollläuft oder ob er gerade auf Akku läuft, merkt man erst, wenn etwas
ausgefallen ist.

Home Assistant könnte das anzeigen, sieht aber nur sich selbst:

1. **Die System-Monitor-Integration misst den Rechner, auf dem Home Assistant
   läuft** – nicht einen zweiten.
2. **Das Board hat eigene Chips**, einen Lüfterregler und einen Strommesser für
   den Akku. Kein Standardwerkzeug liest sie aus.
3. **Ein zweiter Home-Assistant-Rechner** nur zum Messen wäre offensichtlich
   übertrieben.

## ✅ Die Lösung

Ein Container auf dem CM4, der die Werte liest und über den ohnehin vorhandenen
MQTT-Broker an Home Assistant schickt. Er meldet sich über **MQTT-Discovery** als
Gerät an – in Home Assistant ist nichts von Hand einzutragen.

| | |
|---|---|
| 🖥️ **System** | Temperatur, CPU, Last, Speicher, Swap, Belegung, Startzeit, Betriebssystem, WLAN |
| 🌀 **Lüfter** | Drehzahl aus dem Kernel-Treiber. Die Regelung macht der Kernel, nicht der Container. |
| 🔋 **Akkupufferung** | Spannung, Ladestand und Strom aus dem INA219 des Boards |

## ⚖️ Was es leistet – und was nicht

**Leistet:** Eine Meldung pro Minute mit allen Werten, ein Gerät mit gut zwei
Dutzend Entitäten in Home Assistant. Wird der Container angehalten, zeigen sie
sofort `unavailable`; fällt der Rechner oder das Netz aus, nach spätestens
anderthalb Minuten.

**Leistet nicht:** Herunterfahren bei leerem Akku. Der Container meldet den
Ladestand; was daraus folgt, entscheidet eine Automation in Home Assistant.

**Leistet auch nicht:** Genaue Akkuwerte. Der Ladestand ist aus der Spannung
geschätzt, der Strom löst auf 1 mA auf. Für „läuft auf Akku, bald leer" reicht
das, für eine Restlaufzeit nicht.

> ⚠️ **Nur für dieses Board.** Lüfter und Akku setzen den EMC2301 und den INA219
> des Waveshare CM4-POE-UPS-BASE voraus. Auf anderer Hardware laufen die
> Systemwerte, Lüfter und Akku bleiben leer.

## 🧱 Aufbau

```
   Waveshare CM4-POE-UPS-BASE
   ┌──────────────────────────────────────────────┐
   │  CM4                                         │
   │   ├ /proc, /sys ────────────┐                │
   │   │                         │                │
   │   └ I2C-Bus 10              │                │
   │       ├ 0x2f EMC2301 ── Kernel regelt Lüfter │
   │       │                 └ /sys/class/hwmon ──┤
   │       └ 0x43 INA219 ── Akku, per smbus2 ─────┤
   │                                              │
   │               Container system_sensors ◀─────┘
   └───────────────────────────│──────────────────┘
                               │ MQTT, jede Minute
                               ▼
                    Mosquitto ──▶ Home Assistant
```

## 🚀 Schnellstart

Voraussetzung: Raspberry Pi OS Lite 64 Bit, Docker mit Compose-Plugin, I2C und
Lüftertreiber eingerichtet wie in
**[docs/installation.md](docs/installation.md)** beschrieben.

```bash
git clone https://github.com/tsgwiro1/system_sensor.git /home/pi/system_sensors
cd /home/pi/system_sensors
cp src/settings.example.yaml src/settings.yaml
$EDITOR src/settings.yaml       # Broker, Zugang, Gerätename
docker compose up -d --build
docker logs -f system_sensors   # wartet auf „Connected to broker"
```

Danach erscheint in Home Assistant unter *MQTT* ein neues Gerät.

## 📡 Die Sensoren

| Gruppe | Sensoren |
|---|---|
| Rechner | Temperatur, Taktfrequenz, CPU, Last 1/5/15 min, Arbeitsspeicher, Swap |
| Speicher | Belegung `/`, beliebig viele weitere Laufwerke |
| Netz | Upload, Download, Adresse, WLAN-Feldstärke und -Name |
| System | Startzeit, letzte Meldung, Hostname, Betriebssystem, Architektur, Paketaktualisierungen, Unterspannung |
| Board | Lüfterdrehzahl, Akkuspannung, Ladestand, Akkustrom |

Jeder lässt sich einzeln abschalten. Die vollständige Liste mit Einheiten,
Quellen und bekannten Mängeln steht in
**[docs/home-assistant.md](docs/home-assistant.md)**.

## 📚 Dokumentation

| Datei | Inhalt |
|---|---|
| [docs/installation.md](docs/installation.md) | Vom frischen System zum Gerät in Home Assistant, mit Kontrolle nach jedem Schritt |
| [docs/betrieb.md](docs/betrieb.md) | Alltag: Zustand ablesen, Einstellungen ändern, neue Fassung einspielen, Meldungen im Log |
| [docs/home-assistant.md](docs/home-assistant.md) | Topics, Gerät, Entitäten, bekannte Mängel, Sensoren wieder entfernen |
| [docs/entscheidungen.md](docs/entscheidungen.md) | Warum es so gebaut ist – Herkunft, Hardware, Messwerte, Grenzen |
| [CHANGELOG.md](CHANGELOG.md) | Was sich je Version geändert hat, und warum |

## 🧬 Herkunft

Der Code beruht auf **[Sennevds/system_sensors](https://github.com/Sennevds/system_sensors)**.
`system_sensors.py` ist unverändert übernommen, `sensors.py` um Lüfter, Akku und
Versionsmeldung erweitert. Der Treiber für den INA219 stammt aus der Demo von
Waveshare zum [CM4-POE-UPS-BASE](https://www.waveshare.com/wiki/CM4-POE-UPS-BASE).
Neu geschrieben sind der Container und die Dokumentation.

Was genau woher kommt, steht in
[docs/entscheidungen.md](docs/entscheidungen.md#herkunft).

## 📊 Gemessene Werte

> ⚠️ **Alles aus einer Installation**, nicht aus einer Messreihe: CM4 Rev 1.1
> mit 4 GB auf dem CM4-POE-UPS-BASE, Debian 13, NVMe-SSD, WLAN, Meldung einmal
> pro Minute.

| | gemessen |
|---|---|
| CPU-Zeit | rund **0,12 s je Minute** |
| Arbeitsspeicher | **16 MB** |
| Dauer einer Meldung | 0,37 s, davon 0,25 s für die drei Akkuwerte |
| Temperatur im Leerlauf | 42 °C, Lüfter steht |
| Akku am PoE, voll geladen | 4,144 V, rund −1 mA |
| Image | **732 MB** – zu gross, siehe [Entscheidungen](docs/entscheidungen.md#was-es-kostet) |

## ⚠️ Haftung

Der Container läuft mit `privileged: true` und Zugriff auf `/dev`. Er liest
nur, aber er könnte mehr. Wer ihn auf einem Rechner mit fremden Diensten
betreibt, sollte das bewusst entscheiden.

Die Akkuwerte sind Näherungen und kein Ersatz für eine Abschaltung, die bei
leerem Akku zuverlässig greift.

Keine geprüfte Software, keine Gewähr, Nutzung auf eigene Gefahr.

## 📄 Lizenz

MIT – siehe [LICENSE](LICENSE). Urheberrecht bei Senne (2019) für den
übernommenen Code und bei Roger Widmer (2026) für die Erweiterungen.
