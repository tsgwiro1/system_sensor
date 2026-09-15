# Installation

Von einem laufenden Raspberry Pi OS auf dem CM4 bis zum Gerät in Home
Assistant. Jeder Schritt endet mit einer Kontrolle – stimmt die nicht, hat
Weitermachen keinen Zweck.

Rechne mit **einer halben Stunde**, den Neustart eingeschlossen.

> ⚠️ **Die `settings.yaml` muss vor dem ersten Start existieren.** Docker legt
> für eine fehlende Datei im Volume stillschweigend ein **Verzeichnis** gleichen
> Namens an. Das Programm findet dann keine Einstellungen, und das Verzeichnis
> muss von Hand wieder entfernt werden.

---

## Inhalt

1. [Voraussetzungen](#1-voraussetzungen)
2. [I2C freischalten](#2-i2c-freischalten)
3. [Lüftertreiber laden](#3-lüftertreiber-laden)
4. [Docker](#4-docker)
5. [Projekt ablegen](#5-projekt-ablegen)
6. [Einstellungen](#6-einstellungen)
7. [Bauen und starten](#7-bauen-und-starten)
8. [Externe Laufwerke (optional)](#8-externe-laufwerke-optional)

---

## 1. Voraussetzungen

**Hardware**

- Raspberry Pi Compute Module 4
- Waveshare **CM4-POE-UPS-BASE** mit eingesetztem Akku

Auf einem anderen Board laufen die allgemeinen Sensoren, Lüfter und Akku liefern
dann keine Werte.

**Software**

- Raspberry Pi OS Lite, 64 Bit. Geprüft mit Debian 13 „Trixie".
- Ein MQTT-Broker, den Home Assistant nutzt – im Normalfall das Add-on
  *Mosquitto broker* – samt Benutzer und Passwort für diesen Rechner.
- In Home Assistant die MQTT-Integration mit eingeschalteter Discovery. Das ist
  die Voreinstellung.

---

## 2. I2C freischalten

Der Container spricht die Chips des Boards über `/dev/i2c-10` an. Dafür das
Kernelmodul `i2c-dev` beim Start laden:

```bash
echo i2c-dev | sudo tee /etc/modules-load.d/i2c.conf
```

und in `/boot/firmware/config.txt` die I2C-Busse einschalten:

```text
dtparam=i2c_arm=on
dtparam=i2c_vc=on
```

**Kontrolle** folgt nach dem Neustart in Schritt 3.

---

## 3. Lüftertreiber laden

Der Lüfter hängt an einem EMC2301 auf demselben Bus. Der Kernel-Treiber
**regelt ihn selbst** – das Projekt liest nur die Drehzahl ab. Ans Ende von
`/boot/firmware/config.txt`:

```text
dtoverlay=i2c-fan,emc2301,i2c_csi_dsi,midtemp=45000,maxtemp=60000
```

`midtemp` und `maxtemp` sind die Stützpunkte der Kennlinie in Milligrad: Ab
45 °C läuft der Lüfter an, ab 60 °C mit voller Drehzahl.

```bash
sudo reboot
```

**Kontrolle:**

```bash
ls /dev/i2c-10
cat /sys/class/hwmon/hwmon*/name
```

`/dev/i2c-10` existiert, und unter den Namen steht `emc2305` – so meldet sich
der Treiber für beide Chipvarianten. Fehlt er, ist die Overlay-Zeile nicht
wirksam; Tippfehler in `config.txt` meldet der Pi nirgends.

---

## 4. Docker

Docker Engine mit Compose-Plugin nach der
[offiziellen Anleitung für Debian](https://docs.docker.com/engine/install/debian/)
installieren.

**Kontrolle:**

```bash
docker compose version
```

---

## 5. Projekt ablegen

```bash
git clone https://github.com/tsgwiro1/system_sensor.git /home/pi/system_sensors
cd /home/pi/system_sensors
cp src/settings.example.yaml src/settings.yaml
```

Ohne `git` tut es auch eine Kopie des Verzeichnisses; entscheidend ist nur, dass
`Dockerfile`, `docker-compose.yaml`, `requirements.txt` und `src/` beisammen
liegen.

**Kontrolle:** `ls -l src/settings.yaml` zeigt eine **Datei**, kein Verzeichnis.

---

## 6. Einstellungen

`src/settings.yaml` bearbeiten:

| Schlüssel | Bedeutung |
|---|---|
| `mqtt.hostname` | Adresse des Brokers |
| `mqtt.port` | Standard `1883` |
| `mqtt.user`, `mqtt.password` | Zugang am Broker |
| `deviceName` | Name des Geräts in Home Assistant. Nach der Einrichtung nicht mehr ändern, siehe [home-assistant.md](home-assistant.md#das-gerät) |
| `client_id` | Kennung am Broker. Leer lassen genügt, der Broker vergibt dann eine |
| `timezone` | Zeitzone für `last_boot` und `last_message`, z. B. `Europe/Zurich` |
| `update_interval` | Sekunden zwischen zwei Meldungen, Standard `60` |
| `sensors` | Schalter je Sensor. Ein fehlender Schlüssel gilt als eingeschaltet |
| `sensors.external_drives` | Weitere Laufwerke, siehe [Schritt 8](#8-externe-laufwerke-optional) |

Die Liste aller Sensoren steht in [home-assistant.md](home-assistant.md#entitäten).

---

## 7. Bauen und starten

Das Image wird auf dem CM4 selbst gebaut. Der erste Bau dauert einige Minuten.

```bash
docker compose up -d --build
docker logs -f system_sensors
```

**Kontrolle im Log:**

```text
Sending config message to host...
Connected to broker
```

**Kontrolle am Bus:**

```bash
docker exec system_sensors i2cdetect -y -r 10
```

In der Zeile `20` steht unter `f` ein `UU` – der Lüfterregler, vom Kernel
belegt. In der Zeile `40` steht unter `3` die `43` – der Strommesser des Akkus.

**Kontrolle in Home Assistant:** Unter *Einstellungen → Geräte & Dienste →
MQTT* erscheint ein Gerät `<deviceName> Sensors` mit allen eingeschalteten
Sensoren. Nach spätestens `update_interval` Sekunden tragen sie Werte.

Steht im Log `Authentication failed.`, stimmen Benutzer oder Passwort nicht. Der
Container beendet sich dann und wird von Docker neu gestartet, bis die Anmeldung
gelingt. Nach der Korrektur in `src/settings.yaml` verbindet er sich beim
nächsten Versuch von selbst, sofort mit `docker compose restart`.

---

## 8. Externe Laufwerke (optional)

Der Container sieht nur, was ihm eingebunden wird. Ein Laufwerk braucht deshalb
**zwei** Einträge – einen in `docker-compose.yaml`:

```yaml
    volumes:
      - /media/storage:/media/storage:ro
```

und einen in `src/settings.yaml`:

```yaml
sensors:
  external_drives:
    Storage: /media/storage
```

Danach `docker compose up -d`. Home Assistant erhält die Sensoren
`Disk Use Storage` und `Disk Free Storage`.

**Kontrolle:** Fehlt der Eintrag in `docker-compose.yaml`, steht im Log
`Storage is not mounted to host.` und die Sensoren werden nicht angelegt.

---

Wie der Container danach aktuell bleibt, steht in
[betrieb.md](betrieb.md#neue-version-einspielen).
