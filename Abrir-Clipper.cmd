@echo off
setlocal
set "PSModulePath=%SystemRoot%\System32\WindowsPowerShell\v1.0\Modules"
cd /d "%~dp0"
echo TomaCut - preparacion y arranque
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Preparar-Clipper.ps1"
if errorlevel 1 (
  echo No se pudo preparar TomaCut. Revisa el mensaje y vuelve a intentar.
  pause
  exit /b 1
)