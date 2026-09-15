# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.1.0] - 2026-09-15

IP-Adressen von LAN und WLAN getrennt, aktive Verbindung als eigener Sensor.

### Added

- `ip_lan` und `ip_wlan` – die IPv4-Adressen von LAN (`eth0`) und WLAN
  (`wlan0`) getrennt. Hat eine Schnittstelle keine Adresse, zeigt der Sensor
  „unbekannt".
- `connection` – ob die Standardroute gerade über LAN oder WLAN läuft. Sind
  beide verbunden, gilt die Route mit der kleinsten Metrik; fällt das LAN aus,
  zeigt der Sensor `WLAN`.

### Removed

- `host_ip`. Er meldete die Adresse der Standardroute, ohne zu sagen, zu
  welcher Schnittstelle sie gehört, und wechselte beim Ausfall des LAN
  unbemerkt auf die WLAN-Adresse. Die Entität wird beim Start aus Home
  Assistant entfernt.

## [1.0.0] - 2026-09-15

Umbau auf den Stand der übrigen Repositories: Dokumentation, feste
Entity-IDs mit deutschen Namen, bereinigte Sensoren und korrigierte Akkuwerte.

### Added

- Anleitung zum Einspielen einer neuen Version. Der Neubau mit `--pull` holt
  dabei auch die aktuellen Sicherheitsupdates ins Image.
- Abgeschaltete und entfernte Sensoren verschwinden aus Home Assistant. Beim
  Senden der Discovery erhalten sie eine leere retained Nachricht auf ihr
  Topic, worauf Home Assistant die Entität löscht.
- Temperatur und Akkustrom senden `state_class: measurement`. Home Assistant
  führt für beide eine Langzeitstatistik.
- `disk_free` – freier Platz der Systempartition in GiB, mit Geräteklasse
  `data_size`. Für jedes Laufwerk unter `external_drives` kommt
  `disk_free_<name>` dazu ([#1](https://github.com/tsgwiro1/system_sensor/issues/1)).
- Die Discovery gibt die Entity-ID fest vor (`default_entity_id`), unabhängig
  vom Namen. Die IDs entsprechen denen, die Home Assistant bisher aus den Namen
  abgeleitet hat; bestehende Entitäten behalten ihre ID ohnehin.

### Changed

- Der Container heisst `system_sensors` statt `system_sensors_test`. Beim
  nächsten `docker compose up -d --build` ersetzt Compose den alten Container;
  Home Assistant sieht dabei wenige Sekunden `unavailable`.
- README neu gegliedert. Installation, Betrieb, Home Assistant und die Gründe
  hinter dem Aufbau stehen jetzt in eigenen Dokumenten unter `docs/`.
- Das README-Beispiel nennt Platzhalter statt der Broker-Adresse und des
  Gerätenamens der eigenen Installation. Diese Werte stehen in einer
  gitignorierten `ANLAGE.md`.
- `.gitignore` auf die Einträge reduziert, die dieses Projekt tatsächlich
  betreffen.
- Dockerfile als UTF-8 gespeichert. Es lag in ISO-8859-1 vor, der Umlaut im
  Kommentar erschien als Ersatzzeichen.
- Das Image kommt ohne `python3-apt`, `gcc` und `python3-dev` aus. Alle
  Python-Pakete liegen für arm64 fertig gebaut vor.
- Die Entitäten tragen kurze deutsche Namen ohne vorangestellten Gerätenamen;
  Home Assistant setzt ihn selbst davor. Aus „keller Sensors keller
  Temperature" wird „keller Temperatur". Die Entity-IDs bleiben gleich.
- Das Gerät heisst wie `deviceName`, ohne „Sensors". Hersteller ist
  Raspberry Pi, das Modell kommt aus dem Device Tree, und die Version dieses
  Projekts steht als Firmware auf der Geräteseite.
- `disk_use` zeigt das Symbol einer Festplatte statt einer SD-Karte,
  `power_status` das Raspberry-Pi-Symbol, die Akkuspannung zwei
  Nachkommastellen.
- paho-mqtt wird mit der Callback-Schnittstelle Version 2 verwendet; die
  `DeprecationWarning` beim Start entfällt.
- Die Abhängigkeiten in `requirements.txt` sind auf die eingesetzte
  Hauptversion begrenzt, damit ein Neubau keine inkompatible neue Version
  einbaut: `paho-mqtt>=2.1,<3`, `psutil>=7,<8`, `PyYAML>=6,<7`,
  `smbus2>=0.6,<1`. `rpi_bad_power` steht fest auf 0.1.0, der letzten
  Version, unverändert seit 2020. `pytz` bleibt offen – neue Versionen bringen nur
  Zeitzonendaten.
- Der Akkustrom wird auf 0,1 mA gerundet gemeldet statt mit drei
  Nachkommastellen. Der Strommesser löst ohnehin nur auf rund 1 mA auf.

### Removed

- `net_tx` und `net_rx`. Beide teilten sich einen Zwischenspeicher; der
  Download meldete dadurch fast immer 0 mit Ausreissern über 1 Gbit/s.
- `updates`. Der Sensor fragte die apt-Datenbank des Containers ab statt die
  des Hosts und meldete immer 0.
- `script_version`. Die Version steht auf der Geräteseite; die Entität wird
  beim Start aus Home Assistant entfernt.

### Fixed

- LICENSE nennt wieder den ursprünglichen Urheber. Der Code beruht auf
  [Sennevds/system_sensors](https://github.com/Sennevds/system_sensors), das
  unter MIT steht; dessen Copyright-Hinweis war durch den eigenen ersetzt
  worden. Die MIT-Lizenz verlangt, dass er erhalten bleibt – jetzt stehen beide
  Zeilen darin.
- Messwerte und Discovery-Nachrichten werden als JSON erzeugt statt aus
  Textstücken zusammengesetzt. Ein Wert mit Anführungszeichen – etwa eine
  WLAN-Kennung – machte bisher die ganze Meldung ungültig, und Home Assistant
  verwarf alle Werte dieser Minute.
- Bei falschen Zugangsdaten meldete das Programm `Authentication failed.`, lief
  aber ohne Verbindung weiter und sendete nichts. Es beendet sich jetzt, und
  Docker startet es neu, bis die Anmeldung gelingt. Auch die Antwort
  „Bad user name or password" gilt als Anmeldefehler, bisher nur
  „Not authorized".
- Negative Rohwerte des Strommessers wurden mit 65535 statt 65536
  umgerechnet und lagen um eine Stufe daneben: −0,914 statt −1,067 mA beim
  Akkustrom. Dasselbe galt für Shunt-Spannung und Leistung.

### Security

- Scheiterte das Senden der Discovery, schrieb das Programm die gesamten
  Einstellungen ins Log, samt MQTT-Passwort. Die Ausgabe ist entfernt.

## [0.9] - 2026-05-09

Erste lauffähige Fassung für das Waveshare CM4-POE-UPS-BASE. Ohne Tag.

### Added

- `fan_rpm` – Lüfterdrehzahl aus dem Kernel-Treiber. Der Treiber wird über
  seinen Namen im hwmon-Baum gesucht, nicht über eine feste `hwmonN`-Nummer.
- `bat_v`, `bat_percent`, `bat_charge_curr` – Spannung, Ladestand und Strom
  der USV aus dem INA219 auf I2C-Bus 10, Adresse `0x43`. Der Treiber
  `usv_status.py` stammt aus der Demo von Waveshare.
- `script_version` – meldet `__version__` aus `sensors.py`.
- Dockerfile und `docker-compose.yaml` für den Bau direkt auf dem CM4, mit
  Python 3.11.

### Changed

- Übernommen aus Sennevds/system_sensors: `system_sensors.py` im Stand vom
  31.10.2021, `sensors.py` im Stand vom 04.02.2022.
- `wifi_ssid` fragt `wlan0` ausdrücklich ab und trägt nicht mehr die
  unpassende Geräteklasse `signal_strength`.

[Unreleased]: https://github.com/tsgwiro1/system_sensor/compare/v1.1.0...HEAD
[1.1.0]: https://github.com/tsgwiro1/system_sensor/releases/tag/v1.1.0
[1.0.0]: https://github.com/tsgwiro1/system_sensor/releases/tag/v1.0.0
[0.9]: https://github.com/tsgwiro1/system_sensor/commit/fecaf76
