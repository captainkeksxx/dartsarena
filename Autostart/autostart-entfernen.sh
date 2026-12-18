#!/bin/sh
# Entfernt den Darts-Arena-Autostart (beide Varianten) wieder.
# Aufruf: sh Autostart/autostart-entfernen.sh
GEF=0
AD="${XDG_CONFIG_HOME:-$HOME/.config}/autostart/darts-arena.desktop"
[ -f "$AD" ] && rm -f "$AD" && echo "Entfernt: $AD" && GEF=1
UD="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/darts-arena.service"
if [ -f "$UD" ]; then
  systemctl --user disable --now darts-arena.service 2>/dev/null
  rm -f "$UD"; systemctl --user daemon-reload 2>/dev/null
  echo "Entfernt: systemd-Dienst darts-arena (gestoppt)"; GEF=1
fi
if crontab -l 2>/dev/null | grep -q "darts-starten.sh"; then
  crontab -l 2>/dev/null | grep -v "darts-starten.sh" | crontab -
  echo "Entfernt: crontab-Eintrag"; GEF=1
fi
[ "$GEF" = 0 ] && echo "Kein Darts-Arena-Autostart gefunden."
exit 0
