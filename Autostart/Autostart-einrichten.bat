@echo off
rem Darts Arena beim Windows-Start automatisch starten.
rem Legt eine Verknuepfung im Autostart-Ordner an (nur fuer diesen Benutzer, keine Admin-Rechte noetig).
cd /d "%~dp0.."
echo.
echo  Darts Arena - Autostart einrichten
echo  ----------------------------------
echo  [1] MIT Monitor   - Browser oeffnet sich am PC
echo  [2] OHNE Monitor  - nur Server, Bedienung per Tablet/Handy, Neustart bei Absturz
echo.
choice /c 12 /n /m "Auswahl (1 oder 2): "
if errorlevel 2 (set TARGET=Darts-Starten-ohne-Monitor.bat) else (set TARGET=Darts-Starten.bat)
set "ARGS="
choice /c jn /n /m "Mit Auto-Update von GitHub (PC holt Updates selbst)? (j/n): "
if errorlevel 2 goto nosync
if "%TARGET%"=="Darts-Starten-ohne-Monitor.bat" set "ARGS=ohne-monitor"
set TARGET=Darts-Starten-Sync.bat
:nosync
set "DIR=%CD%\"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$l=Join-Path ([Environment]::GetFolderPath('Startup')) 'Darts Arena.lnk'; $s=(New-Object -ComObject WScript.Shell).CreateShortcut($l); $s.TargetPath=Join-Path $env:DIR $env:TARGET; $s.Arguments=$env:ARGS; $s.WorkingDirectory=$env:DIR; $s.WindowStyle=1; $s.Save(); Write-Host ('Angelegt: '+$l)"
if errorlevel 1 (echo Fehler beim Anlegen der Verknuepfung.) else (echo Fertig: Beim naechsten Windows-Start laeuft %TARGET% automatisch ^(im sichtbaren Fenster - Fenster schliessen = beenden^).)
echo Entfernen: Autostart-entfernen.bat
pause
