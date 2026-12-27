@echo off
cd /d "%~dp0"
set "TEMP=%~dp0temp"
set "TMP=%~dp0temp"
set "PYTHONPYCACHEPREFIX=%~dp0temp\pycache"
if not exist "%TEMP%" mkdir "%TEMP%"
if not exist ".venv\Scripts\python.exe" (
  echo Falta el entorno local. Consulta README.md para prepararlo.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m app %*
if errorlevel 1 pause
