# System Sensors für Waveshare CM4-POE-UPS-BASE

Dieses Projekt stellt einen leichtgewichtigen Docker-Container bereit, der spezifische Hardware-Sensoren eines **Raspberry Pi Compute Module 4 (CM4)** in Kombination mit dem **Waveshare CM4-POE-UPS-BASE** Board ausliest und via MQTT an Home Assistant sendet.

Es nutzt native Linux-64-Bit-Kernel-Treiber und ist darauf optimiert, ohne fehleranfällige Drittanbieter-Skripte direkt mit der Hardware (Lüfter-Controller und USV-Batterie) zu kommunizieren.

## 1. Hardware & Voraussetzungen

Dieses Skript ist **nicht** für generische Raspberry Pi Setups gedacht, sondern exakt auf folgende Hardware-Kombination zugeschnitten:

* **Core:** Raspberry Pi Compute Module 4 (CM4)
* **Base Board:** Waveshare CM4-POE-UPS-BASE
* **Betriebssystem:** Raspberry Pi OS Lite (64-Bit), getestet unter Debian 13 "Trixie".
* **Lüfter-Controller:** EMC2301 / EMC2305 (über I2C Bus 10)
* **USV-Sensor:** INA219 Chip (über I2C Bus 10, Adresse `0x43`)
* **Abhängigkeiten:** Laufender MQTT-Broker (z. B. Mosquitto via Home Assistant) und installierte Docker Engine.

## 2. System-Vorbereitung (Host OS)

Damit der Docker-Container auf die Hardware des Waveshare-Boards zugreifen kann, müssen die nativen I2C-Treiber und das Hardware-Overlay für den Lüfter auf dem Host-System aktiviert werden.

### 2.1 I2C-Bus aktivieren

Der I2C-Bus muss für User-Space-Anwendungen (wie Docker) freigegeben werden.
Erstelle oder bearbeite die Datei `/etc/modules-load.d/i2c.conf` (als *root*):

```bash
sudo nano /etc/modules-load.d/i2c.conf

```

Füge folgende Zeile ein:

```text
i2c-dev

```

### 2.2 Nativen Lüfter-Treiber laden

Das Waveshare-Board nutzt einen dedizierten PWM-Chip für den Lüfter. Wir verwenden den offiziellen Kernel-Treiber (`i2c-fan` / `emc2305`), der über den CSI/DSI I2C-Bus (Bus 10) kommuniziert.

Bearbeite die Datei `/boot/firmware/config.txt` (als *root*):

```bash
sudo nano /boot/firmware/config.txt

```

Füge am Ende der Datei folgende Zeile hinzu:

```text
dtoverlay=i2c-fan,emc2301,i2c_csi_dsi,midtemp=45000,maxtemp=60000

```

*(Die Parameter `midtemp` und `maxtemp` steuern die automatische Drehzahlkurve bei 45°C bzw. 60°C).*

**Wichtig:** Starte das System nach diesen Änderungen neu (`sudo reboot`).

## 3. Installation

Das Projekt wird via `docker compose` direkt auf dem CM4 gebaut (`build: .`), um die spezifische Architektur optimal zu nutzen.

1. Klone oder kopiere die Projektdateien in ein Verzeichnis (z. B. `/home/pi/system_sensors`).
2. Die Verzeichnisstruktur sollte wie folgt aussehen:
```text
system_sensors/
├── Dockerfile
├── docker-compose.yaml
├── requirements.txt
└── src/
    ├── sensors.py
    ├── settings.yaml
    ├── system_sensors.py
    └── usv_status.py

```



### 3.1 Docker Compose Konfiguration

Die beiliegende `docker-compose.yaml` mountet essenzielle Systempfade (`/sys`, `/proc`, `/dev`), damit das Python-Skript Hardware-Daten lesen kann. Der Modus `privileged: true` ist zwingend erforderlich, um auf die I2C-Geräte des Waveshare-Boards zuzugreifen.

## 4. Konfiguration (`settings.yaml`)

Alle Einstellungen für MQTT und die gewünschten Sensoren werden in der `src/settings.yaml` vorgenommen.

**Beispielkonfiguration:**

```yaml
mqtt:
  hostname: 192.168.0.7  # IP-Adresse deines MQTT-Brokers
  port: 1883
  user: dein_mqtt_user
  password: dein_mqtt_password
deviceName: timbuktu
client_id: timbuktu_sensors
timezone: Europe/Zurich
update_interval: 60
sensors:
  script_version: true   # Version des Skripts ausgeben
  temperature: true
  fan_rpm: true          # Dynamisch gesuchter Lüfter (emc2305/emc2301)
  bat_v: true            # USV Spannung (INA219)
  bat_percent: true      # USV Batterie-Prozent (INA219)
  bat_charge_curr: true  # USV Strom (INA219)
  # ... weitere Standard-Sensoren (cpu_usage, disk_use, etc.)

```

## 5. Besonderheiten der Hardware-Implementierung

### 5.1 Dynamische Lüfter-Erkennung

Linux kann Hardware-Monitor-Nummern (`hwmon0`, `hwmon1`, etc.) nach Updates oder Neustarts rotieren. Das Skript `sensors.py` umgeht dieses Problem, indem es dynamisch den `/sys/class/hwmon/`-Baum durchsucht.
Es sucht explizit nach den Namen `emc2305`, `emc2301` oder `pwmfan` und liest automatisch den dazugehörigen Dateipfad (`fan1_input`) aus. Wird kein Lüfter gefunden, wird eine Fehlermeldung ins Docker-Log geschrieben.

### 5.2 Waveshare USV (INA219)

Die USV-Werte werden über das dedizierte Skript `usv_status.py` ausgelesen. Dieses kommuniziert via `smbus2` direkt über I2C-Bus 10 mit der Adresse `0x43`.

### 5.3 Versionskontrolle

Das Skript verfügt über eine interne Versionierung. Die Variable `__version__` ist in der `sensors.py` definiert. Wenn in der `settings.yaml` der Schlüssel `script_version: true` gesetzt ist, wird diese Version als Sensor an Home Assistant übermittelt.

## 6. Betrieb & Überwachung

**Container bauen und starten:**

```bash
cd /home/pi/system_sensors
docker compose up -d --build

```

**Logs prüfen (Wichtig für Fehlersuche):**

```bash
docker logs -f system_sensors_test

```

*Eine erfolgreiche Verbindung wird im Log mit `Connected to broker` bestätigt.*

**Updates einspielen:**
Sollten Änderungen an den `.py`-Dateien vorgenommen werden (z. B. Erhöhung der `__version__`), muss der Container neu gebaut werden:

```bash
docker compose up -d --build

```

Nur die `settings.yaml` kann bearbeitet werden, ohne dass ein Neustart der Docker-Engine erforderlich ist; hier reicht ein:

```bash
docker compose restart

```

## 7. Home Assistant Integration

Das Skript nutzt MQTT Auto-Discovery. Sobald die Verbindung zum Broker steht und keine Fehler auftreten, taucht ein neues Gerät mit dem in der `settings.yaml` konfigurierten Namen (z. B. *timbuktu*) automatisch im MQTT-Integrations-Dashboard von Home Assistant auf. Alle konfigurierten Sensoren sind sofort einsatzbereit.
