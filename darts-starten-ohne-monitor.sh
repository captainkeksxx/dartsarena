#!/bin/sh
# Darts Arena OHNE Monitor am PC (Bedienung per Tablet/Handy im WLAN) – Linux/macOS.
# - öffnet keinen Browser
# - startet den Server nach einem Absturz nach 5 s neu
# - beendet sich, wenn der Server schon läuft (Port belegt)
# Start:      sh darts-starten-ohne-monitor.sh
# Autostart:  sh Autostart/autostart-einrichten.sh
exec sh "$(dirname "$0")/darts-starten.sh" ohne-monitor
