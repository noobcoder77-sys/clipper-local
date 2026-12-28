$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:TEMP = Join-Path $PSScriptRoot 'temp'
$env:TMP = $env:TEMP
$env:PYINSTALLER_CONFIG_DIR = Join-Path $env:TEMP 'pyinstaller-cache'
$env:PYTHONPYCACHEPREFIX = Join-Path $env:TEMP 'pycache'
$pythonExe = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
if (!(Test-Path -LiteralPath $pythonExe)) { throw 'Falta el entorno local. Consulta README.md.' }
# Carpeta portable: evita extraer cientos de MB en C: al iniciar, como ocurre con --onefile.
& $pythonExe -m PyInstaller --noconfirm --onedir --windowed --name TomaCut --icon app/brand/icon.ico --add-data "app/brand/icon.ico:app/brand" --version-file app/brand/windows-version.txt --distpath dist --workpath build --exclude-module PySide6.QtWebEngineCore --exclude-module PySide6.QtWebEngineWidgets --exclude-module PySide6.QtPdf launcher.py
if ($LASTEXITCODE -ne 0) { throw 'Falló el empaquetado.' }
# Windows 11 ya proporciona la API ICU de Qt. PyInstaller puede recoger por PATH
# otra icuuc.dll de terceros, con símbolos distintos, que impide cargar QtWidgets.
$conflictingIcu = Join-Path $PSScriptRoot 'dist/TomaCut/_internal/icuuc.dll'
if (Test-Path -LiteralPath $conflictingIcu) { Remove-Item -LiteralPath $conflictingIcu }
$toolsDir = Join-Path $PSScriptRoot 'dist/TomaCut/tools'
New-Item -ItemType Directory -Force -Path $toolsDir | Out-Null
foreach ($toolName in @('ffmpeg', 'ffprobe')) {
    $localTool = Join-Path $PSScriptRoot "tools/$toolName.exe"
    $toolPath = if (Test-Path -LiteralPath $localTool) { $localTool } else { (Get-Command "$toolName.exe" -ErrorAction Stop).Source }
    Copy-Item -LiteralPath $toolPath -Destination (Join-Path $toolsDir "$toolName.exe")
}
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'README.md') -Destination 'dist/TomaCut/README.md'
if (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'VALIDACION.md')) {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'VALIDACION.md') -Destination 'dist/TomaCut/VALIDACION.md'
}
Write-Host 'Listo: dist/TomaCut/TomaCut.exe. Conserva toda la carpeta.'
