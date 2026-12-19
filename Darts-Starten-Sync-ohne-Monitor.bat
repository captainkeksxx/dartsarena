@echo off
rem Darts Arena OHNE Monitor + AUTO-UPDATE von GitHub (Windows).
rem - kein Browser am PC, Bedienung per Handy/Tablet im WLAN (http://PC-IP:8780)
rem - holt vor dem Start und alle 2 Minuten den neuesten Stand von GitHub
rem - Fenster schliessen = Darts Arena beenden
rem Gleich wie: Darts-Starten-Sync.bat ohne-monitor
call "%~dp0Darts-Starten-Sync.bat" ohne-monitor
