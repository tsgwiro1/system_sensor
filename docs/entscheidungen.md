# Entscheidungen und Messwerte

Dieses Dokument erklärt, **warum** es so gebaut ist. Die Schritte zum Nachbauen
stehen in [installation.md](installation.md).

Die Zahlen stammen aus einer laufenden Anlage: Raspberry Pi Compute Module 4
Rev 1.1 mit 4 GB auf dem Waveshare CM4-POE-UPS-BASE, Debian 13, NVMe-SSD,
angebunden über WLAN, gemessen im September 2026.

---

## Inhalt

- [Herkunft](#herkunft)
- [Warum ein Container](#warum-ein-container)
- [Warum `privileged` und das Netz des Hosts](#warum-privileged-und-das-netz-des-hosts)
- [Der Lüfter regelt sich selbst](#der-lüfter-regelt-sich-selbst)
- [Lüfter nach Namen suchen, nicht nach Nummer](#lüfter-nach-namen-suchen-nicht-nach-nummer)
- [Die USV als eigener Prozess](#die-usv-als-eigener-prozess)
- [Akkustand aus der Spannung](#akkustand-aus-der-spannung)
- [Auflösung des Akkustroms](#auflösung-des-akkustroms)
- [Was `disk_use` misst](#was-disk_use-misst)
- [Keine Langzeitstatistik](#keine-langzeitstatistik)
- [Was es kostet](#was-es-kostet)
- [Grenzen](#grenzen)

---

## Herkunft

Das Projekt ist **kein Neubau**, sondern eine Weiterführung von
[Sennevds/system_sensors](https://github.com/Sennevds/system_sensors) (MIT).
Ein Vergleich mit dessen gesamtem Verlauf ergibt:

| Datei | Herkunft |
|---|---|
| `src/system_sensors.py` | unverändert aus Upstream, Stand [`cad2c4b`](https://github.com/Sennevds/system_sensors/tree/cad2c4b) vom 31.10.2021 |
| `src/sensors.py` | Upstream [`424876c`](https://github.com/Sennevds/system_sensors/tree/424876c) vom 04.02.2022; eigen sind Lüfter, USV und Skriptversion, rund 90 von 429 Zeilen |
| `src/usv_status.py` | INA219-Treiber aus der Demo von Waveshare zum [CM4-POE-UPS-BASE](https://www.waveshare.com/wiki/CM4-POE-UPS-BASE) |
| `Dockerfile`, `docker-compose.yaml`, `requirements.txt` | neu geschrieben |

Upstream hat sich seither weiterentwickelt. Diese Fassung folgt ihm nicht: Sie
zielt auf eine bestimmte Hardware, und ihr Container ist anders gebaut als der
von Upstream, der ursprünglich für 32-Bit-ARM gedacht war.

## Warum ein Container

Die Abhängigkeiten – psutil, paho-mqtt, smbus2, rpi_bad_power – kommen in eine
eigene Python-Umgebung, nicht ins System. Ein Update von Raspberry Pi OS kann
sie nicht beschädigen, und das Programm kann das System nicht beschädigen.

Gebaut wird auf dem CM4 selbst. Ein fertiges Image aus einer Registry wäre
bequemer, müsste aber für arm64 gebaut und irgendwo gepflegt werden – für einen
einzelnen Rechner ist der Bau vor Ort einfacher.

## Warum `privileged` und das Netz des Hosts

Das Programm misst den **Host**, nicht den Container. Deshalb:

| Einstellung | Wofür |
|---|---|
| `network_mode: host` | Netzwerkzähler, `host_ip` und `/proc/net/wireless` zeigen die Schnittstellen des Hosts statt der virtuellen des Containers |
| `privileged: true`, `/dev` | Zugriff auf `/dev/i2c-10` |
| `/sys` nur lesend | Lüfter im hwmon-Baum, Temperatur, Unterspannung |
| `/proc` nur lesend | Last, Speicher, Startzeit |
| `/etc/os-release` nur lesend | `host_os` meldet das Betriebssystem des Hosts, nicht das des Images |

`privileged` ist grosszügiger als nötig; eingegrenzt auf das eine Gerät würde es
auch gehen. Auf einem Rechner, der nur eigene Dienste trägt, lohnt der Aufwand
nicht.

## Der Lüfter regelt sich selbst

Die Regelung übernimmt der Kernel über das Overlay `i2c-fan` mit zwei
Stützpunkten, 45 °C und 60 °C. Das Programm liest nur die Drehzahl.

Eine eigene Regelung im Programm hätte einen Nachteil, der schwerer wiegt als
jede feinere Kennlinie: **Steht der Container, steht der Lüfter.** Der
Kernel-Treiber läuft, solange der Rechner läuft.

Gemessen: Bei 42 °C im Leerlauf steht der Lüfter. In zehn Tagen lief er einige
Male kurz an, mit 1000 bis 1600 rpm.

## Lüfter nach Namen suchen, nicht nach Nummer

Linux nummeriert die hwmon-Geräte in der Reihenfolge, in der die Treiber laden.
Auf der Anlage ist der Lüfter `hwmon3`, nach NVMe, CPU-Fühler und
Spannungsüberwachung. Kommt ein Treiber hinzu oder lädt einer schneller, rutscht
die Nummer.

`get_fanrpm()` geht deshalb alle `/sys/class/hwmon/hwmon*/name` durch und nimmt
das erste Gerät namens `emc2305`, `emc2301` oder `pwmfan`. Der Treiber meldet
sich auch für einen EMC2301 als `emc2305`.

## Die USV als eigener Prozess

Die Werte des INA219 holt `sensors.py` nicht über einen Import, sondern ruft je
Wert `usv_status.py` als eigenen Python-Prozess auf. Das ist Erbe der
Waveshare-Demo, die als Kommandozeilenprogramm gebaut ist.

Jeder Aufruf schreibt Kalibrierung und Konfiguration neu, bevor er liest. Ein
Test, ob die erste Messung danach veraltet ist, fiel negativ aus: Direkt nach dem
Schreiben und eine Sekunde später lieferte der Chip denselben Wert.

Gemessen kosten die drei Aufrufe zusammen **0,25 s** je Meldung, alle übrigen
Sensoren 0,03 s. Bei einer Meldung pro Minute ist das vertretbar.

Auf dem Bus liegen drei Teilnehmer:

| Adresse | Chip |
|---|---|
| `0x2f` | EMC2301, vom Kernel belegt (`UU`) |
| `0x43` | INA219 |
| `0x51` | vermutlich die Echtzeituhr des Boards, hier nicht genutzt |

## Akkustand aus der Spannung

`bat_percent` ist keine Messung, sondern eine lineare Umrechnung der
Akkuspannung: 3,0 V gelten als 0 %, 4,2 V als 100 %.

Das ist eine Näherung. Die Entladekurve einer Lithium-Zelle ist nicht linear,
und unter Last sinkt die Spannung, ohne dass Ladung fehlt. Für die Frage „läuft
der Rechner auf Akku, und ist der fast leer?" reicht es. Eine Restlaufzeit lässt
sich daraus nicht ablesen.

Gemessen am vollen Akku am PoE: 4,144 V, das ergibt 95 %.

## Auflösung des Akkustroms

Der INA219 misst die Spannung über einem Shunt von 0,01 Ω in Schritten von
10 µV. Das ergibt eine echte Auflösung von **1 mA**. Die Kalibrierung legt eine
Stromstufe von 0,1524 mA fest – das Register ist damit feiner eingeteilt, als
die Messung dahinter auflöst.

Gemessen am vollen Akku am PoE: Shunt −0,01 mV, Stromregister −7 Stufen, also
rund −1 mA. Das ist physikalisch plausibel: Ein voller Akku nimmt kaum noch
Strom auf.

Nicht gemessen ist bisher das Verhalten beim Entladen, also Vorzeichen und
Grösse des Stroms, wenn der Rechner tatsächlich auf Akku läuft.

## Was `disk_use` misst

Im Container ist `/` das Overlay-Dateisystem von Docker. psutil meldet dafür die
Belegung des Dateisystems, auf dem Docker seine Daten ablegt – auf einer
gewöhnlichen Installation liegt `/var/lib/docker` auf der Systempartition, und
der Wert entspricht `df /` auf dem Host.

Liegt `/var/lib/docker` auf einem eigenen Laufwerk, misst `disk_use` dieses.

## Keine Langzeitstatistik

Kein Sensor sendet `state_class`. Ohne sie legt Home Assistant keine
Langzeitstatistik an. Für Werte wie Last, Speicher oder Belegung, die man
vor allem als aktuellen Zustand braucht, spart das Platz in der Datenbank.

## Was es kostet

| | gemessen |
|---|---|
| CPU-Zeit in 43 Tagen | 2 h 09 min – rund **0,12 s je Minute** |
| Arbeitsspeicher des Hauptprozesses | **16 MB** |
| Eine Meldung, alle Sensoren | 0,37 s, davon 0,25 s für die USV |
| Grösse des Images | **732 MB** |

Das Image ist gross für ein Programm dieser Art. Aufgeschlüsselt nach Schichten:

| Schicht | Grösse |
|---|---|
| Basis `python:3.11-slim-bookworm` | 174 MB |
| `apt-get install` mit `python3-apt`, `i2c-tools`, `wireless-tools`, `gcc`, `python3-dev` | **370 MB** |
| `pip install` | 21 MB |
| Code | 57 kB |

Mehr als die Hälfte stammt aus den Systempaketen. `gcc` und `python3-dev`
ziehen einen vollständigen Compiler samt Debian-eigenem Python nach, obwohl
alle Python-Pakete für arm64 fertig gebaut vorliegen.

## Grenzen

- **Nur dieses Board.** Lüfter und USV sind auf den EMC2301 und den INA219 an Bus
  10, Adresse `0x43` festgelegt.
- **Kein Herunterfahren bei leerem Akku.** Die Waveshare-Demo enthielt dafür
  eine Schleife; sie ist hier auskommentiert. Wer das braucht, löst es über eine
  Automation in Home Assistant oder einen eigenen Dienst auf dem Host.
- **Kein Wert ohne Broker.** Das Programm puffert nichts. Was während eines
  Ausfalls des Brokers gemessen wird, geht verloren.
