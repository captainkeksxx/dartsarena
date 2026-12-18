#!/bin/sh
# Darts Arena starten (macOS/Linux).
# Doppelklick: öffnet automatisch ein Terminal, in dem der Server läuft.
# Terminal schließen oder Strg+C = Server beendet.
cd "$(dirname "$0")" || exit 1
DIR="$(pwd)"
SELF="$DIR/$(basename "$0")"
cd "$DIR/App" || exit 1   # Server + HTML liegen im Unterordner App

# Ohne Monitor (Bedienung per Tablet/Handy):  sh darts-starten.sh ohne-monitor
# kein Browser am PC, Neustart nach Absturz. Autostart z. B. per crontab:  @reboot sh /pfad/darts-starten.sh ohne-monitor
if [ "$1" = "ohne-monitor" ]; then
  export DARTS_NO_BROWSER=1
  while true; do
    python3 darts_server.py
    rc=$?
    [ "$rc" = 3 ] && { echo "Server läuft bereits (Port belegt)."; exit 0; }
    echo "Server beendet (Code $rc) – Neustart in 5 Sekunden …"
    sleep 5
  done
fi

# Schon in einem Terminal? Dann direkt starten.
if [ -t 1 ]; then
  exec python3 darts_server.py
fi

# Sonst ein Terminal öffnen und dieses Skript darin erneut starten.
for t in x-terminal-emulator gnome-terminal konsole xfce4-terminal mate-terminal lxterminal tilix kitty alacritty xterm; do
  command -v "$t" >/dev/null 2>&1 || continue
  case "$t" in
    gnome-terminal|tilix) exec "$t" -- sh "$SELF" ;;
    kitty)                exec "$t" sh "$SELF" ;;
    *)                    exec "$t" -e sh "$SELF" ;;
  esac
done

# Kein Terminal gefunden: trotzdem starten (läuft dann unsichtbar).
exec python3 darts_server.py
