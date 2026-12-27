@echo off
cd /d "%~dp0"
echo Clipper Local - preparacion y arranque
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Preparar-Clipper.ps1"
if errorlevel 1 (
  echo No se pudo preparar Clipper. Revisa el mensaje y vuelve a intentar.
  pause
)