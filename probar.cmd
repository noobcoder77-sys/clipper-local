@echo off
cd /d "%~dp0"
set "TEMP=%~dp0temp"
set "TMP=%~dp0temp"
set "PYTHONPYCACHEPREFIX=%~dp0temp\pycache"
".venv\Scripts\python.exe" -m pytest --basetemp=temp\pytest %*
