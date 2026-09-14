# Entscheidungen und Messwerte

Dieses Dokument erklärt, **warum** es so gebaut ist. Die Schritte zum Nachbauen
stehen in [installation.md](installation.md).

Die Zahlen stammen aus einer laufenden Anlage: Raspberry Pi Compute Module 4
Rev 1.1 mit 4 GB auf dem Waveshare CM4-POE-UPS-BASE, Debian 13, NVMe-SSD,
angebunden über WLAN.

---

## Inhalt

- [Herkunft](#herkunft)
- [Warum ein Container](#warum-ein-container)
- [Warum `privileged` und das Netz des Hosts](#warum-privileged-und-das-netz-des-hosts)
- [Der Lüfter regelt sich selbst](#der-lüfter-regelt-sich-selbst)
- [Genauigkeit der Akkuwerte](#genauigkeit-der-akkuwerte)
- [Was `disk_use` misst](#was-disk_use-misst)
- [Keine Langzeitstatistik](#keine-langzeitstatistik)
- [Was es kostet](#was-es-kostet)
- [Grenzen](#grenzen)

---

## Herkunft

Das Projekt baut auf
[Sennevds/system_sensors](https://github.com/Sennevds/system_sensors) (MIT) auf:

| Datei | Herkunft |
|---|---|
| `src/system_sensors.py` | aus Upstream, Stand [`cad2c4b`](https://github.com/Sennevds/system_sensors/tree/cad2c4b) |
| `src/sensors.py` | Upstream [`424876c`](https://github.com/Sennevds/system_sensors/tree/424876c), erweitert um Lüfter, Akku und Skriptversion |
| `src/usv_status.py` | INA219-Treiber aus der Demo von Waveshare zum [CM4-POE-UPS-BASE](https://www.waveshare.com/wiki/CM4-POE-UPS-BASE) |
| `Dockerfile`, `docker-compose.yaml`, `requirements.txt` | eigen |

## Warum ein Container

Die Abhängigkeiten – psutil, paho-mqtt, smbus2, rpi_bad_power – liegen in einer
eigenen Python-Umgebung, nicht im System. Ein Update von Raspberry Pi OS kann
sie nicht beschädigen, und das Programm kann das System nicht beschädigen.

## Warum `privileged` und das Netz des Hosts

Das Programm misst den **Host**, nicht den Container. Deshalb:

| Einstellung | Wofür |
|---|---|
| `network_mode: host` | `host_ip` und die WLAN-Werte zeigen die Schnittstellen des Hosts statt der virtuellen des Containers |
| `privileged: true`, `/dev` | Zugriff auf `/dev/i2c-10` |
| `/sys` nur lesend | Lüfter, Temperatur, Unterspannung |
| `/proc` nur lesend | Last, Speicher, Startzeit |
| `/etc/os-release` nur lesend | `host_os` meldet das Betriebssystem des Hosts, nicht das des Images |

## Der Lüfter regelt sich selbst

Die Regelung übernimmt der Kernel über das Overlay `i2c-fan` mit zwei
Stützpunkten, 45 °C und 60 °C. Das Programm liest nur die Drehzahl.

So läuft die Kühlung unabhängig vom Container: **Steht der Container, dreht der
Lüfter trotzdem**, solange der Rechner läuft.

Gemessen: Bei 42 °C im Leerlauf steht der Lüfter. Unter Last läuft er mit 1000
bis 1600 rpm an.

## Genauigkeit der Akkuwerte

**Ladestand:** `bat_percent` ist eine lineare Umrechnung der Akkuspannung –
3,0 V gelten als 0 %, 4,2 V als 100 %. Die Entladekurve einer Lithium-Zelle ist
nicht linear, und unter Last sinkt die Spannung, ohne dass Ladung fehlt. Für
„läuft auf Akku, und ist der fast leer?" reicht das, für eine Restlaufzeit
nicht.

**Strom:** Der INA219 misst über einem Shunt von 0,01 Ω und löst damit auf
rund **1 mA** auf.

Gemessen am vollen Akku am PoE: 4,144 V, 95 %, rund −1 mA.

## Was `disk_use` misst

Im Container ist `/` das Overlay-Dateisystem von Docker. Gemeldet wird deshalb
die Belegung des Dateisystems, auf dem `/var/lib/docker` liegt – auf einer
gewöhnlichen Installation die Systempartition, und der Wert entspricht `df /`
auf dem Host.

Liegt `/var/lib/docker` auf einem eigenen Laufwerk, misst `disk_use` dieses.

## Keine Langzeitstatistik

Kein Sensor sendet `state_class`. Ohne sie legt Home Assistant keine
Langzeitstatistik an und spart den Platz in der Datenbank. Last, Speicher oder
Belegung braucht man vor allem als aktuellen Wert.

## Was es kostet

| | gemessen |
|---|---|
| CPU-Zeit | rund **0,12 s je Minute** |
| Arbeitsspeicher | **16 MB** |
| Eine Meldung, alle Sensoren | 0,28 s, davon 0,25 s für die drei Akkuwerte |
| Grösse des Images | 732 MB |

## Grenzen

- **Nur dieses Board.** Lüfter und Akku sind auf den EMC2301 und den INA219 an
  Bus 10, Adresse `0x43` festgelegt.
- **Kein Herunterfahren bei leerem Akku.** Wer das braucht, löst es über eine
  Automation in Home Assistant oder einen eigenen Dienst auf dem Host.
- **Kein Wert ohne Broker.** Das Programm puffert nichts. Was während eines
  Ausfalls des Brokers gemessen wird, geht verloren.
