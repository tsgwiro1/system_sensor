# Betrieb

Was nach der [Installation](installation.md) im Alltag zu tun ist. Alle Befehle
laufen auf dem Pi im Projektverzeichnis, etwa `/home/pi/system_sensors`.

---

## Inhalt

- [Zustand ablesen](#zustand-ablesen)
- [Einstellungen ändern](#einstellungen-ändern)
- [Neue Version einspielen](#neue-version-einspielen)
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

In Home Assistant trägt `Letzte Meldung` den Zeitpunkt der letzten Meldung.
**Bleibt er stehen, meldet der Container nicht mehr.**

## Einstellungen ändern

`src/settings.yaml` ist in den Container eingebunden, nicht eingebaut. Nach einer
Änderung genügt:

```bash
docker compose restart
```

Ein Sensor, der dabei auf `false` gesetzt wurde, verschwindet aus Home
Assistant, siehe [home-assistant.md](home-assistant.md#entitäten).

## Neue Version einspielen

Was eine neue Version ändert, steht im [CHANGELOG](../CHANGELOG.md).
`src/settings.yaml` bleibt beim Aktualisieren erhalten; muss sie angepasst
werden, steht es dort.

Ist das Verzeichnis ein Klon:

```bash
git pull                       # oder eine bestimmte Version: git checkout v1.0.0
docker compose build --pull
docker compose up -d
docker image prune -f
```

Ist es eine Kopie, zuerst vom Arbeitsrechner aus die neuen Dateien übertragen
und danach auf dem Pi dieselben drei Befehle ab `docker compose build`:

```bash
rsync -av --exclude .git --exclude ANLAGE.md --exclude src/settings.yaml \
  ./ pi@<rechner>:/home/pi/system_sensors/
```

`--pull` holt ein neueres Basis-Image mit den aktuellen Sicherheitsupdates von
Debian und Python, `docker image prune -f` räumt das alte Image weg. Das System
im Container aktualisiert sich nur so – der Neubau lohnt sich deshalb **auch
ohne neue Version** alle paar Monate.

Während des Neustarts zeigt Home Assistant einige Sekunden `unavailable`.

**Kontrolle:** `docker logs --tail 20 system_sensors` endet mit
`Connected to broker`, und in Home Assistant zeigt die Geräteseite unter
*Firmware* die neue Version.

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
| `Authentication failed.` | Benutzer oder Passwort am Broker falsch. Der Container beendet sich und startet neu, bis die Anmeldung gelingt; nach der Korrektur `docker compose restart`. |
| `Connection failed: <Grund>` | Der Broker hat die Verbindung aus einem anderen Grund abgelehnt. Das Programm versucht es selbst weiter. |
| `Error: No supported fan (emc2305, emc2301, pwmfan) found` | Der Lüftertreiber ist nicht geladen, siehe [Installation, Schritt 3](installation.md#3-lüftertreiber-laden). |
| `<Name> is not mounted to host.` | Ein Eintrag unter `external_drives` ist im Container nicht eingebunden, siehe [Installation, Schritt 8](installation.md#8-externe-laufwerke-optional). |
| `Could not find settings.yaml` | Die Einstellungsdatei fehlt oder ist ein Verzeichnis geworden, siehe [Installation](installation.md). |
| `Program killed: running cleanup code` | Normales Anhalten. |
