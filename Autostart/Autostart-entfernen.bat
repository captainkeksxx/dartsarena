@echo off
rem Entfernt den Darts-Arena-Autostart wieder.
set "LNK=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Darts Arena.lnk"
if exist "%LNK%" (del "%LNK%" && echo Autostart entfernt.) else (echo Kein Darts-Arena-Autostart gefunden.)
pause
