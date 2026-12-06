# Fitness-App (Prototyp)

Stand: Startseite, Aktivitäten, begründeter Halbmarathon-Plan, Journal. Alle Werte außer dem Journal sind
**Beispieldaten**. Garmin, Essen und Barcode-Scan fehlen noch.

## Lokal starten (Laptop)

    python -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    APP_PASSWORD='dein-passwort' uvicorn app.main:app --reload

Dann `http://localhost:8000` öffnen (Benutzername egal, Passwort wie gesetzt).
Nur für lokale Tests ohne Passwort: `APP_ALLOW_OPEN=1 uvicorn app.main:app`.

## Als Container (Docker, Portainer)

    cp .env.example .env     # Passwort eintragen
    docker compose up --build -d

- Die Datenbank liegt im Volume `fitness-data` (`/data/app.db`). Sichere diese Datei regelmäßig.
- In Portainer: Stack aus dem Git-Repository erstellen (die Build-Anweisung braucht den Projektordner)
  und `APP_PASSWORD` unter „Environment variables“ eintragen.
- Das Image ist ARM64-tauglich (läuft auf dem Raspberry Pi). Auf dem Pi zu bauen dauert etwas länger.
- Speicher auf 512 MB und eine CPU begrenzt, damit Home Assistant nicht leidet.

## Sicherheit

- Das Passwort wird per HTTP Basic Auth übertragen. Ohne HTTPS ist es im Heimnetz mitlesbar.
  Setze einen Reverse Proxy oder Tailscale davor, besonders für die Handy-Kamera (später).
- Den Port nicht ins Internet freigeben.

## Als Nächstes

1. Garmin-Anbindung: Klasse `GarminSource` in `app/data.py` mit denselben Methoden wie `SampleSource`
2. Essen mit Barcode-Scan
3. Planlogik mit echten Uhrdaten (`adapt_day` in `app/planner.py`)
