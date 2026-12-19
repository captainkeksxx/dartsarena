#!/bin/sh
# Darts Arena starten MIT AUTO-UPDATE von GitHub (Dart-PC, Linux/macOS).
# Einmal den ganzen Ordner haben (z. B. von github.com/captainkeksxx/dartsarena als ZIP) und dann diese Datei starten:
#   - holt vor dem Start den neuesten Stand von GitHub in DIESEN Ordner (braucht curl + tar oder unzip, kein Git)
#   - läuft in einem eigenen Terminal-Fenster: Fenster schließen = Server beendet
#   - prüft im Betrieb alle 2 Minuten GitHub:
#       neue HTML  → die offene Seite lädt sich selbst neu (im Menü sofort, sonst nach dem Spiel)
#       neuer Server (darts_server.py) → Server startet automatisch neu
#   - Server abgestürzt → Neustart nach 5 s
#   - kein Internet / GitHub nicht erreichbar → startet einfach die lokale Kopie
# Aufruf: sh darts-starten-sync.sh [ohne-monitor]   (ohne-monitor = kein Browser am PC)
# Andere Quelle: DARTS_REPO=besitzer/repo   Prüfintervall: DARTS_SYNC_S=120

main() {
cd "$(dirname "$0")" || exit 1
HIER="$(pwd -P)"
MODE="$1"
REPO="${DARTS_REPO:-captainkeksxx/dartsarena}"

# Per Doppelklick gestartet (kein Terminal)? Dann ein Terminal öffnen und darin neu starten.
if [ ! -t 1 ] && [ -z "$DARTS_IM_TERMINAL" ] && [ -n "$DISPLAY$WAYLAND_DISPLAY" ]; then
  export DARTS_IM_TERMINAL=1
  for t in x-terminal-emulator gnome-terminal konsole xfce4-terminal mate-terminal lxterminal tilix kitty alacritty xterm; do
    command -v "$t" >/dev/null 2>&1 || continue
    case "$t" in
      gnome-terminal|tilix) exec "$t" -- sh "$HIER/darts-starten-sync.sh" "$@" ;;
      kitty)                exec "$t" sh "$HIER/darts-starten-sync.sh" "$@" ;;
      *)                    exec "$t" -e sh "$HIER/darts-starten-sync.sh" "$@" ;;
    esac
  done
fi

jetzt() { date +%H:%M:%S; }

# Neuesten Stand holen. $1 = ganz (alles außer dieser Datei) | app (nur App/). Rückgabe 0 = etwas geändert.
holen() {
  command -v curl >/dev/null 2>&1 || { echo "[$(jetzt)] curl fehlt – keine Updates."; return 1; }
  vf="$HIER/.version"; [ "$1" = app ] && vf="$HIER/.version-app"
  neu="$(curl -fsS --max-time 10 -H 'Accept: application/vnd.github.sha' "https://api.github.com/repos/$REPO/commits/main" 2>/dev/null)"
  case "$neu" in [0-9a-f][0-9a-f][0-9a-f][0-9a-f]*) ;; *) [ "$1" = app ] || echo "[$(jetzt)] GitHub nicht erreichbar – starte lokale Kopie."; return 1 ;; esac
  alt="$(cat "$vf" 2>/dev/null)"
  [ "$neu" = "$alt" ] && { [ "$1" = app ] || echo "[$(jetzt)] Stand ist aktuell."; return 1; }
  tmp="$(mktemp -d 2>/dev/null || echo "/tmp/darts-update.$$")"; mkdir -p "$tmp"
  if ! curl -fsSL --max-time 180 "https://codeload.github.com/$REPO/tar.gz/$neu" | tar xzf - -C "$tmp" 2>/dev/null; then
    echo "[$(jetzt)] Download fehlgeschlagen – starte lokale Kopie."; rm -rf "$tmp"; return 1
  fi
  src="$(find "$tmp" -mindepth 1 -maxdepth 1 -type d | head -n 1)"
  [ -f "$src/App/DartsArena.html" ] || { echo "[$(jetzt)] Download unvollständig."; rm -rf "$tmp"; return 1; }
  if [ "$1" = app ]; then
    cp -f "$src/App/"* "$HIER/App/"
  else
    rm -f "$src/darts-starten-sync.sh" "$src/Darts-Starten-Sync.bat" "$src/Darts-Starten-Sync-ohne-Monitor.bat"   # laufende Datei nie überschreiben
    rm -rf "$src/.github"
    (cd "$src" && tar cf - .) | (cd "$HIER" && tar xf - --no-same-owner)
    printf '%s\n' "$neu" > "$HIER/.version-app"
  fi
  printf '%s\n' "$neu" > "$vf"
  rm -rf "$tmp"
  echo "[$(jetzt)] Neuer Stand von GitHub geholt (${neu%"${neu#???????}"})."
  return 0
}
fp() { cksum < "$HIER/App/darts_server.py" 2>/dev/null; }

holen ganz
[ -f "$HIER/App/darts_server.py" ] || { echo "App/darts_server.py fehlt."; [ -t 0 ] && read -r _; exit 1; }

[ "$MODE" = ohne-monitor ] && export DARTS_NO_BROWSER=1
SPID=""
starten() { (cd "$HIER/App" && exec python3 darts_server.py) & SPID=$!; export DARTS_NO_BROWSER=1; }  # Browser nur beim ersten Start
beenden() { [ -n "$SPID" ] && kill "$SPID" 2>/dev/null; wait "$SPID" 2>/dev/null; }
trap 'beenden; exit 0' INT TERM HUP
starten
echo "[$(jetzt)] Läuft. Dieses Fenster schließen (oder Strg+C) = Darts Arena beenden."
ALT="$(fp)"; T=0; INT="${DARTS_SYNC_S:-120}"
while true; do
  sleep 2; T=$((T+2))
  if ! kill -0 "$SPID" 2>/dev/null; then
    wait "$SPID"; rc=$?
    if [ "$rc" = 3 ]; then echo "[$(jetzt)] Darts Arena läuft bereits (Port belegt) – dieses Fenster schließt in 10 s."; sleep 10; exit 0; fi
    echo "[$(jetzt)] Server beendet (Code $rc) – Neustart in 5 s …"; sleep 5; starten; ALT="$(fp)"; continue
  fi
  if [ "$T" -ge "$INT" ]; then
    T=0
    holen app >/dev/null 2>&1
    NEU="$(fp)"
    if [ -n "$NEU" ] && [ "$NEU" != "$ALT" ]; then
      echo "[$(jetzt)] Neuer Server – starte neu …"; beenden; ALT="$NEU"; starten
    fi
  fi
done
}
main "$@"
exit
