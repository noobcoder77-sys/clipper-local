param([switch]$PrepareOnly,[switch]$RepairOnline)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$root = $PSScriptRoot
Set-Location -LiteralPath $root
$rt = Join-Path $root '.clipper-runtime'
$download = Join-Path $rt 'downloads'
$tools = Join-Path $root 'tools'
$envDir = Join-Path $rt 'venv'
$venvPy = Join-Path $envDir 'Scripts\python.exe'
$venvGui = Join-Path $envDir 'Scripts\pythonw.exe'
$lock = Join-Path $root 'requirements-windows.lock'
$ready = Join-Path $rt 'ready.json'
$expected = (Get-FileHash -LiteralPath $lock -Algorithm SHA256).Hash
$complete = $false
if(Test-Path -LiteralPath $ready) {
    try {
        $state = Get-Content -LiteralPath $ready -Raw | ConvertFrom-Json
        $complete = ($state.root -eq $root -and $state.lock -eq $expected -and
            $state.python -eq '3.15.3' -and $state.ffmpeg -eq '9.0.2' -and
            (Test-Path -LiteralPath $venvPy) -and (Test-Path -LiteralPath $venvGui) -and
            (Test-Path -LiteralPath (Join-Path $tools 'ffmpeg.exe')) -and
            (Test-Path -LiteralPath (Join-Path $tools 'ffprobe.exe')) -and (Test-Path -LiteralPath (Join-Path $tools 'ffmpeg-license\LICENSE')))
    } catch { $complete = $false }
}
foreach($name in @('PYTHONHOME','PYTHONPATH','VIRTUAL_ENV','CLIPPER_FFMPEG','CLIPPER_FFPROBE')) {
    [Environment]::SetEnvironmentVariable($name,$null,'Process')
}
$env:CLIPPER_HOME = $root
$env:PYTHONNOUSERSITE = '1'
$env:PYTHONUTF8 = '1'
$env:UV_CACHE_DIR = Join-Path $rt 'cache'
$env:UV_PYTHON_INSTALL_DIR = Join-Path $rt 'python'
$env:UV_PYTHON_BIN_DIR = Join-Path $rt 'bin'
$env:UV_PYTHON_NO_REGISTRY = '1'
$env:UV_NO_CONFIG = '1'
$env:UV_LINK_MODE = 'copy'
$env:UV_NO_MODIFY_PATH = '1'
$env:UV_PYTHON_PREFERENCE = 'only-managed'

function Get-VerifiedArchive([string]$Url,[string]$Name,[string]$Hash) {
    $file = Join-Path $download $Name
    if((Test-Path -LiteralPath $file) -and (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -eq $Hash) { return $file }
    $part = $file + '.partial'
    Write-Host "Descargando $Name..."
    Invoke-WebRequest -UseBasicParsing -Uri $Url -OutFile $part
    if((Get-FileHash -LiteralPath $part -Algorithm SHA256).Hash -ne $Hash) {
        throw "Hash incorrecto: $Name. No se ejecutara ni extraera el archivo."
    }
    Move-Item -LiteralPath $part -Destination $file -Force
    return $file
}
function Install-ArchiveFiles($zip,$names,$destination) {
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $archive = [IO.Compression.ZipFile]::OpenRead($zip)
    try {
        New-Item -ItemType Directory -Force -Path $destination | Out-Null
        foreach($name in $names) {
            $matches = @($archive.Entries | Where-Object { $_.Name -eq $name })
            if($matches.Count -ne 1) { throw "Archivo no identificado de forma unica: $name" }
            [IO.Compression.ZipFileExtensions]::ExtractToFile($matches[0],(Join-Path $destination $name),$true)
        }
    } finally { $archive.Dispose() }
}
function Run-Checked($exe,$argv) {
    & $exe @argv
    if($LASTEXITCODE -ne 0) { throw "Fallo de preparacion ($LASTEXITCODE): $exe" }
}

if($RepairOnline) { $env:UV_OFFLINE = '0' }
elseif($state -and $state.root -ne $root -and $state.lock -eq $expected -and
       (Test-Path -LiteralPath (Join-Path $rt 'cache'))) {
    $env:UV_OFFLINE = '1'
    Write-Host 'Se movio la carpeta. Reparando la ruta con los archivos locales.'
}
if(!$complete) {
    if($env:UV_OFFLINE -ne '1') { Write-Host 'TomaCut: preparacion inicial en esta carpeta. Requiere Internet.' }
    Write-Host 'No necesita permisos de administrador, no cambia PATH ni registra Python en Windows.'
    New-Item -ItemType Directory -Force -Path $rt,$download,$tools,(Join-Path $root 'temp') | Out-Null
    $env:TEMP = $env:TMP = Join-Path $root 'temp'
    $uvZip = Get-VerifiedArchive 'https://github.com/astral-sh/uv/releases/download/0.13.17/uv-x86_64-pc-windows-msvc.zip' 'uv-0.13.17.zip' '36f0b1614657755db8782842a627bc56f293a6275cfc5d14fa2d62b215646a55'
    Install-ArchiveFiles $uvZip @('uv.exe') $rt
    $uv = Join-Path $rt 'uv.exe'
    $base = Join-Path $env:UV_PYTHON_INSTALL_DIR 'cpython-3.15.3-windows-x86_64-none\python.exe'
    if(!(Test-Path -LiteralPath $base)) {
        Run-Checked $uv @('python','install','3.15.3','--no-bin','--no-registry','--no-config')
    }
    if(!(Test-Path -LiteralPath $base)) { throw 'No se encontro Python local.' }
    $version = & $base --version
    if($LASTEXITCODE -ne 0 -or $version -ne 'Python 3.15.3') { throw 'Version inesperada de Python local.' }
    $resolved = (Resolve-Path -LiteralPath $base).Path
    if(!$resolved.StartsWith($rt + [IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)) { throw 'Python localizado fuera de la carpeta de TomaCut.' }
    Run-Checked $uv @('venv','--python',$resolved,'--clear',$envDir)
    Run-Checked $uv @('pip','install','--python',$venvPy,'--index-url','https://pypi.org/simple','--require-hashes','--only-binary',':all:','-r',$lock)
    Run-Checked $uv @('pip','check','--python',$venvPy)
    $ffZip = Get-VerifiedArchive 'https://github.com/GyanD/codexffmpeg/releases/download/9.0.2/ffmpeg-9.0.2-essentials_build.zip' 'ffmpeg-9.0.2.zip' '60f467265b1e312373dbcd92200c2618a74850f98d3d078e94296bb3fa2047ba'
    Install-ArchiveFiles $ffZip @('ffmpeg.exe','ffprobe.exe') $tools
    Install-ArchiveFiles $ffZip @('LICENSE','README.txt') (Join-Path $tools 'ffmpeg-license')
    Run-Checked $venvPy @('-c','from PySide6.QtWidgets import QApplication; import numpy; print(numpy.__version__)')
    Run-Checked (Join-Path $tools 'ffmpeg.exe') @('-version')
    Run-Checked (Join-Path $tools 'ffprobe.exe') @('-version')
    @{root=$root;lock=$expected;python='3.15.3';ffmpeg='9.0.2'} | ConvertTo-Json | Set-Content -LiteralPath $ready -Encoding UTF8
    Write-Host 'Preparacion completa. En adelante no se requiere Internet para usar TomaCut.'
}
$env:CLIPPER_FFMPEG = Join-Path $tools 'ffmpeg.exe'
$env:CLIPPER_FFPROBE = Join-Path $tools 'ffprobe.exe'
if(!$PrepareOnly) {
    Start-Process -FilePath $venvGui -ArgumentList '-m','app' -WorkingDirectory $root -WindowStyle Normal
} else { Write-Host 'TomaCut listo para inicio.' }