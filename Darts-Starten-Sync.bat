@echo off
rem Darts Arena starten MIT AUTO-UPDATE von GitHub (Dart-PC, Windows 10/11 - braucht kein Git).
rem Einmal den ganzen Ordner haben (z. B. github.com/captainkeksxx/dartsarena als ZIP) und dann diese Datei starten:
rem  - holt vor dem Start den neuesten Stand von GitHub in DIESEN Ordner
rem  - prueft im Betrieb alle 2 Minuten: neue HTML = offene Seite laedt sich selbst neu;
rem    neuer Server (darts_server.py) gilt ab dem naechsten Start (Fenster schliessen + neu starten)
rem  - kein Internet / GitHub nicht erreichbar: startet einfach die lokale Kopie
rem Aufruf: Darts-Starten-Sync.bat [ohne-monitor]
setlocal
cd /d "%~dp0"
set "REPO=captainkeksxx/dartsarena"
if defined DARTS_REPO set "REPO=%DARTS_REPO%"
set "MODE=%~1"
if /i "%MODE%"=="sync-loop" goto loop
title Darts Arena - Fenster schliessen = beenden
netstat -an | find ":8780 " | find /i "LISTEN" >nul && (
  echo Darts Arena laeuft bereits ^(Port 8780 belegt^). Dieses Fenster schliesst in 10 Sekunden.
  timeout /t 10 >nul
  exit /b 0
)
call :holen ganz
rem Update-Pruefung im selben Fenster (laeuft im Hintergrund mit): Fenster schliessen beendet Server UND Updates
start "" /b cmd /c ""%~f0" sync-loop"
if /i "%MODE%"=="ohne-monitor" (call "%~dp0Darts-Starten-ohne-Monitor.bat") else (call "%~dp0Darts-Starten.bat")
exit /b 0

:loop
:loop2
timeout /t 120 /nobreak >nul
netstat -an | find ":8780 " | find /i "LISTEN" >nul || exit /b 0
call :holen app
goto loop2

rem ---- Neuesten Stand holen: %1 = ganz (alles ausser dieser Datei) oder app (nur App\) ----
:holen
set "ART=%~1"
set "VF=.version"
if /i "%ART%"=="app" set "VF=.version-app"
set "NEU="
for /f "usebackq delims=" %%s in (`curl -fsS --max-time 10 -H "Accept: application/vnd.github.sha" "https://api.github.com/repos/%REPO%/commits/main" 2^>nul`) do set "NEU=%%s"
if not defined NEU (
  if /i not "%ART%"=="app" echo [%time:~0,8%] GitHub nicht erreichbar - starte lokale Kopie.
  exit /b 0
)
set "ALT="
if exist "%VF%" set /p ALT=<"%VF%"
if "%NEU%"=="%ALT%" (
  if /i not "%ART%"=="app" echo [%time:~0,8%] Stand ist aktuell.
  exit /b 0
)
set "TMPD=%TEMP%\dartsarena-update"
if exist "%TMPD%" rd /s /q "%TMPD%"
md "%TMPD%"
curl -fsSL --max-time 180 -o "%TMPD%\da.zip" "https://codeload.github.com/%REPO%/zip/%NEU%"
if errorlevel 1 (
  echo [%time:~0,8%] Download fehlgeschlagen - starte lokale Kopie.
  exit /b 0
)
tar -xf "%TMPD%\da.zip" -C "%TMPD%"
set "SRC="
for /d %%d in ("%TMPD%\*") do set "SRC=%%d"
if not exist "%SRC%\App\DartsArena.html" (
  echo [%time:~0,8%] Download unvollstaendig - starte lokale Kopie.
  exit /b 0
)
if /i "%ART%"=="app" (
  robocopy "%SRC%\App" "App" /E /R:1 /W:2 /NFL /NDL /NJH /NJS /NP >nul
) else (
  robocopy "%SRC%" "." /E /XD .github /XF Darts-Starten-Sync.bat Darts-Starten-Sync-ohne-Monitor.bat darts-starten-sync.sh /R:1 /W:2 /NFL /NDL /NJH /NJS /NP >nul
  >".version-app" echo %NEU%
)
>"%VF%" echo %NEU%
rd /s /q "%TMPD%" 2>nul
echo [%time:~0,8%] Neuer Stand von GitHub geholt.
exit /b 0
