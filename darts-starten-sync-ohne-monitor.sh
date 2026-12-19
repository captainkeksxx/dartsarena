#!/bin/sh
# Darts Arena OHNE Monitor + AUTO-UPDATE von GitHub (Linux/macOS).
# - kein Browser am PC, Bedienung per Handy/Tablet im WLAN (http://<PC-IP>:8780)
# - holt vor dem Start und alle 2 Minuten den neuesten Stand von GitHub
# - Fenster schließen = Darts Arena beenden
# Gleich wie: sh darts-starten-sync.sh ohne-monitor
exec sh "$(dirname "$0")/darts-starten-sync.sh" ohne-monitor
