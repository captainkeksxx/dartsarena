# Darts Arena – Handy-App

Installierbare Web-App (PWA) für die manuelle Eingabe am Handy/Tablet. Läuft nach dem ersten Öffnen offline.

**Installieren:** Seite in Chrome (Android) öffnen → Menü ⋮ → „App installieren“. iPad: Safari → Teilen → „Zum Home-Bildschirm“.

**Aktualisieren:** Neue `DartsArena.html` mit `tools/build.py` umbauen und hochladen:

    python tools/build.py DartsArena.html .

Die App holt sich die neue Version beim nächsten Start mit Internet.
Autodarts und Geräte-Spiegelung gibt es nur über `darts_server.py` am PC.
