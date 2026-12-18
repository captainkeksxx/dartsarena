@echo off
rem Darts Arena starten (Doppelklick). Braucht Python 3: https://www.python.org/downloads/
cd /d "%~dp0App"
where py >nul 2>nul && (py -3 darts_server.py) || (python darts_server.py)
if errorlevel 1 pause
