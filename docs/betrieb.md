# Betrieb

Was nach der [Installation](installation.md) im Alltag zu tun ist. Alle Befehle
laufen auf dem Pi im Projektverzeichnis, etwa `/home/pi/system_sensors`.

---

## Inhalt

- [Zustand ablesen](#zustand-ablesen)
- [Einstellungen ändern](#einstellungen-ändern)
- [Neue Fassung einspielen](#neue-fassung-einspielen)
- [Stoppen und starten](#stoppen-und-starten)
- [Meldungen im Log](#meldungen-im-log)

---

## Zustand ablesen

```bash
docker compose ps
docker logs --tail 30 system_sensors
```

Gesund sieht so aus: einmal `Sending config message to host...`, danach
`Connected to broker`. Jede neue Verbindung zum Broker – etwa nach einem
Neustart von Home Assistant – schreibt eine weitere Zeile `Connected to broker`.
Mehrere davon untereinander sind normal.

In Home Assistant trägt `sensor.<device>_last_message` den Zeitpunkt der
letzten Meldung. **Bleibt er stehen, meldet der Container nicht mehr** – die
übrigen Sensoren zeigen dann weiter ihren letzten Wert, sofern der Broker den
Ausfall nicht bemerkt hat.

## Einstellungen ändern

`src/settings.yaml` ist in den Container eingebunden, nicht eingebaut. Nach einer
Änderung genügt:

```bash
docker compose restart
```

> ⚠️ **Einen Sensor abzuschalten entfernt ihn nicht aus Home Assistant.** Seine
> Discovery-Nachricht bleibt auf dem Broker liegen. Wie man sie löscht, steht in
> [home-assistant.md](home-assistant.md#einen-sensor-wieder-entfernen).

## Neue Fassung einspielen

Der Code steckt im Image. Jede Änderung an `src/*.py`, `requirements.txt` oder
am `Dockerfile` braucht einen Neubau.

Vom Arbeitsrechner aus, ohne die Einstellungen der Anlage zu überschreiben:

```bash
rsync -av --exclude .git --exclude ANLAGE.md --exclude src/settings.yaml \
  ./ pi@<rechner>:/home/pi/system_sensors/
```

oder auf dem Pi, wenn das Verzeichnis ein Klon ist:

```bash
git pull
```

Dann:

```bash
docker compose up -d --build
docker image prune -f
```

`docker image prune` räumt das alte, nun namenlose Image weg.

**Kontrolle:** `Connected to broker` im Log, und in Home Assistant zeigt
`Script Version` die neue Nummer.

## Stoppen und starten

```bash
docker compose stop      # anhalten, Container bleibt bestehen
docker compose start     # wieder starten
docker compose down      # anhalten und Container entfernen
```

Beim Anhalten meldet das Programm `offline`, Home Assistant zeigt alle Sensoren
als `unavailable`. Stürzt der Container ab oder reisst die Verbindung, setzt der
Broker `offline` über den hinterlegten Letzten Willen.

`restart: unless-stopped` startet den Container nach einem Neustart des Pi
wieder – ausser, er wurde vorher von Hand angehalten.

## Meldungen im Log

| Meldung | Bedeutung |
|---|---|
| `DeprecationWarning: Callback API version 1 is deprecated` | paho-mqtt 2.x läuft im Kompatibilitätsmodus für 1.x. Harmlos. |
| `Authentication failed.` | Benutzer oder Passwort am Broker falsch. Das Programm beendet sich dabei nicht zuverlässig – nach der Korrektur `docker compose restart`. |
| `Error: No supported fan (emc2305, emc2301, pwmfan) found` | Der Lüftertreiber ist nicht geladen, siehe [Installation, Schritt 3](installation.md#3-lüftertreiber-laden). |
| `<Name> is not mounted to host.` | Ein Eintrag unter `external_drives` ist im Container nicht eingebunden, siehe [Installation, Schritt 8](installation.md#8-externe-laufwerke-optional). |
| `Could not find settings.yaml` | Die Einstellungsdatei fehlt oder ist ein Verzeichnis geworden, siehe [Installation](installation.md). |
| `Program killed: running cleanup code` | Normales Anhalten. |
