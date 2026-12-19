@echo off
rem Darts Arena OHNE Monitor am PC (Bedienung per Tablet/Handy im WLAN).
rem - oeffnet keinen Browser auf dem PC
rem - startet den Server nach einem Absturz automatisch neu
rem - fuer den Autostart: Autostart-einrichten.bat
title Darts Arena (ohne Monitor) - Fenster schliessen = beenden
echo Darts Arena ohne Monitor - dieses Fenster schliessen = Server beenden.
cd /d "%~dp0App"
set DARTS_NO_BROWSER=1
set PY=python
where py >nul 2>nul && set PY=py -3
:loop
%PY% darts_server.py
if %errorlevel%==3 (
  echo.
  echo Der Server laeuft bereits ^(Port belegt^). Dieses Fenster schliesst in 10 Sekunden.
  timeout /t 10 >nul
  exit /b 0
)
echo.
echo Server beendet ^(Code %errorlevel%^). Neustart in 5 Sekunden ... Fenster schliessen = endgueltig beenden.
timeout /t 5 /nobreak >nul
goto loop
