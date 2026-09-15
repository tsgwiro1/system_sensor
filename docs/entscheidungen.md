# Entscheidungen und Messwerte

Dieses Dokument erklärt, **warum** es so gebaut ist. Die Schritte zum Nachbauen
stehen in [installation.md](installation.md).

Die Zahlen stammen aus einer laufenden Anlage: Raspberry Pi Compute Module 4
Rev 1.1 mit 4 GB auf dem Waveshare CM4-POE-UPS-BASE, Debian 13, NVMe-SSD,
angebunden über LAN, mit WLAN als Reserve.

---

## Inhalt

- [Herkunft](#herkunft)
- [Warum ein Container](#warum-ein-container)
- [Warum `privileged` und das Netz des Hosts](#warum-privileged-und-das-netz-des-hosts)
- [Der Lüfter regelt sich selbst](#der-lüfter-regelt-sich-selbst)
- [Genauigkeit der Akkuwerte](#genauigkeit-der-akkuwerte)
- [Was `disk_use` und `disk_free` messen](#was-disk_use-und-disk_free-messen)
- [Langzeitstatistik nur für Temperatur und Akkustrom](#langzeitstatistik-nur-für-temperatur-und-akkustrom)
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
| `network_mode: host` | IP-Adressen, Verbindung und WLAN-Werte zeigen die Schnittstellen des Hosts statt der virtuellen des Containers |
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

**Strom:** Der INA219 misst über einem Shunt von 0,01 Ω und löst damit auf
rund **1 mA** auf. Gemeldet wird auf 0,1 mA gerundet. **Positiv heisst
Entladen**, negativ Laden.

**Ladestand:** `bat_percent` ist eine lineare Umrechnung der Akkuspannung –
3,0 V gelten als 0 %, 4,2 V als 100 %. Die Spannung hängt aber auch davon ab,
ob gerade Strom fliesst: Unter Last sinkt sie, beim Laden hebt der Lader sie an.
Der Ladestand springt deshalb beim Umschalten um mehrere Prozentpunkte, ohne
dass sich an der Ladung etwas geändert hat. Eine Restlaufzeit lässt sich daraus
nicht ablesen.

**Ob der Rechner auf Akku läuft**, zeigt der Strom zuverlässiger als der
Ladestand: Auf Akku liegt er bei mehreren hundert Milliampere, am PoE nahe null
oder negativ.

Gemessen, PoE am Switch-Port aus- und wieder eingeschaltet:

| Zustand | Spannung | Strom | Ladestand |
|---|---|---|---|
| am PoE, Akku voll | 4,144 V | −1 mA | 95 % |
| auf Akku, Leerlauf | 4,07–4,11 V | +380 bis +670 mA | 89–92 % |
| PoE wieder an, erste Minute | 4,188 V | −780 mA, abfallend auf −510 mA | 99 % |

## Was `disk_use` und `disk_free` messen

Im Container ist `/` das Overlay-Dateisystem von Docker. Gemeldet werden deshalb
Belegung und freier Platz des Dateisystems, auf dem `/var/lib/docker` liegt –
auf einer gewöhnlichen Installation die Systempartition, und die Werte
entsprechen `df /` auf dem Host.

Liegt `/var/lib/docker` auf einem eigenen Laufwerk, messen beide dieses.

`disk_free` rechnet in GiB, also in Schritten von 1024³ Byte. `df -h` verwendet
dieselbe Einheit, schreibt sie aber als `G`.

## Langzeitstatistik nur für Temperatur und Akkustrom

Nur diese beiden Sensoren senden `state_class`. Bei ihnen lohnt der Verlauf über
Monate: die Erwärmung im Sommer, die Entladungen bei Stromausfall. Last,
Speicher oder Belegung braucht man vor allem als aktuellen Wert – ohne
`state_class` legt Home Assistant für sie keine Langzeitstatistik an und spart
den Platz in der Datenbank.

## Was es kostet

| | gemessen |
|---|---|
| CPU-Zeit | rund **0,12 s je Minute** |
| Arbeitsspeicher | **16 MB** |
| Eine Meldung, alle Sensoren | 0,28 s, davon 0,25 s für die drei Akkuwerte |

## Grenzen

- **Nur dieses Board.** Lüfter und Akku sind auf den EMC2301 und den INA219 an
  Bus 10, Adresse `0x43` festgelegt.
- **Kein Herunterfahren bei leerem Akku.** Wer das braucht, löst es über eine
  Automation in Home Assistant oder einen eigenen Dienst auf dem Host.
- **Kein Wert ohne Broker.** Das Programm puffert nichts. Was während eines
  Ausfalls des Brokers gemessen wird, geht verloren.
