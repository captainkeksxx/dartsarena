#!/bin/sh
# Darts Arena beim Linux-Start automatisch starten (nur für diesen Benutzer, kein root nötig).
#   [1] MIT Monitor  – Eintrag in ~/.config/autostart (startet nach der Anmeldung am Desktop, öffnet den Browser)
#   [2] OHNE Monitor – ebenfalls ~/.config/autostart, aber ohne Browser: nur ein Terminal-Fenster mit dem Server
#                      (Fenster schließen = beenden, Neustart bei Absturz; braucht eine Anmeldung, z. B. automatische Anmeldung)
#   [3] Unsichtbarer Dienst – systemd-Benutzerdienst „darts-arena“ (kein Fenster, läuft mit „linger“ auch ohne Anmeldung)
# Aufruf: sh Autostart/autostart-einrichten.sh [1|2|3] [j|n]   (j = mit Auto-Update von GitHub, darts-starten-sync.sh)     Entfernen: sh Autostart/autostart-entfernen.sh
cd "$(dirname "$0")/.." || exit 1
DIR="$(pwd)"
WAHL="$1"
if [ -z "$WAHL" ]; then
  echo ""
  echo " Darts Arena - Autostart einrichten (Linux)"
  echo " ------------------------------------------"
  echo " [1] MIT Monitor   - Browser öffnet sich nach der Anmeldung"
  echo " [2] OHNE Monitor  - nur Server im Terminal-Fenster, Bedienung per Tablet/Handy (Fenster schließen = beenden)"
  echo " [3] Unsichtbar    - Server als Hintergrund-Dienst, auch ohne Anmeldung (kein Fenster)"
  printf " Auswahl (1, 2 oder 3): "
  read -r WAHL
fi

SYNC="$2"
if [ -z "$SYNC" ]; then
  printf " Mit Auto-Update von GitHub (PC holt Updates selbst)? [j/n]: "
  read -r SYNC
fi
case "$SYNC" in j*|J*|y*|Y*) SYNC=1 ;; *) SYNC=0 ;; esac

if [ "$WAHL" = 1 ] || [ "$WAHL" = 2 ]; then
  ARG=""; [ "$WAHL" = 2 ] && ARG=" ohne-monitor"
  AD="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
  mkdir -p "$AD" || exit 1
  cat > "$AD/darts-arena.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Darts Arena
Comment=Darts Arena Server + Browser
Exec=$( [ "$SYNC" = 1 ] && echo "sh \"$DIR/darts-starten-sync.sh\"$ARG" || echo "sh \"$DIR/darts-starten.sh\"$ARG" )
Path=$DIR
Terminal=false
X-GNOME-Autostart-enabled=true
EOF
  echo "Fertig: $AD/darts-arena.desktop angelegt. Startet beim nächsten Anmelden im Terminal-Fenster (schließen = beenden)."
  exit 0
fi

if [ "$WAHL" != 3 ]; then echo "Abbruch: bitte 1, 2 oder 3 wählen."; exit 1; fi

PY="$(command -v python3)"
if [ -z "$PY" ]; then echo "python3 nicht gefunden – bitte installieren."; exit 1; fi

if command -v systemctl >/dev/null 2>&1 && systemctl --user show-environment >/dev/null 2>&1; then
  UD="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
  mkdir -p "$UD" || exit 1
  if [ "$SYNC" = 1 ]; then
    EXEC="/bin/sh \"$DIR/darts-starten-sync.sh\" ohne-monitor"; WD="$DIR"; ENV=""; PREV=""
  else
    EXEC="\"$PY\" \"$DIR/App/darts_server.py\""; WD="$DIR/App"; ENV="Environment=DARTS_NO_BROWSER=1"; PREV="RestartPreventExitStatus=3"
  fi
  cat > "$UD/darts-arena.service" <<EOF
[Unit]
Description=Darts Arena Server (ohne Monitor)
After=network-online.target

[Service]
WorkingDirectory=$WD
$ENV
ExecStart=$EXEC
Restart=on-failure
RestartSec=5
$PREV

[Install]
WantedBy=default.target
EOF
  systemctl --user daemon-reload
  systemctl --user enable --now darts-arena.service || { echo "Fehler beim Aktivieren des Dienstes."; exit 1; }
  if loginctl enable-linger "$(id -un)" 2>/dev/null; then
    echo "Läuft ab jetzt auch ohne Anmeldung direkt nach dem Hochfahren."
  else
    echo "Hinweis: Damit er auch OHNE Anmeldung startet, einmal ausführen:  sudo loginctl enable-linger $(id -un)"
  fi
  echo "Fertig: Dienst darts-arena läuft. Status: systemctl --user status darts-arena   Log: journalctl --user -u darts-arena"
else
  # Kein systemd: Rückfall auf crontab @reboot
  if [ "$SYNC" = 1 ]; then S="darts-starten-sync.sh"; else S="darts-starten.sh"; fi
  command -v crontab >/dev/null 2>&1 || { echo "Weder systemd (Benutzer) noch crontab gefunden – Autostart bitte von Hand einrichten: sh \"$DIR/$S\" ohne-monitor"; exit 1; }
  LINE="@reboot sh \"$DIR/$S\" ohne-monitor >/dev/null 2>&1"
  ( crontab -l 2>/dev/null | grep -v "darts-starten.sh\\|darts-starten-sync.sh" ; echo "$LINE" ) | crontab - || { echo "Fehler beim Eintragen in crontab."; exit 1; }
  echo "Fertig (crontab @reboot): startet beim nächsten Hochfahren."
fi
