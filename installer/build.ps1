$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

Write-Host '=== Construccion de Pintapp ===' -ForegroundColor Cyan

$Python = (Get-Command py -ErrorAction SilentlyContinue).Source
if (-not $Python) { throw 'No se encontro Python Launcher (py.exe). Instale Python 3.14 de 64 bits.' }

$VersionList = & $Python -0p 2>&1 | Out-String
if ($VersionList -notmatch '(?m)-V:3\.14\s') {
    throw 'Pintapp requiere Python 3.14 de 64 bits para esta compilacion. Instale Python 3.14 y vuelva a ejecutar.'
}

if (Test-Path (Join-Path $ProjectRoot '.venv')) { Remove-Item (Join-Path $ProjectRoot '.venv') -Recurse -Force }
& $Python -3.14 -m venv .venv
if ($LASTEXITCODE -ne 0) { throw 'No se pudo crear el entorno virtual.' }
$VenvPython = Join-Path $ProjectRoot '.venv\Scripts\python.exe'
& $VenvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw 'No se pudo actualizar pip.' }
& $VenvPython -m pip install -r requirements-build.txt
if ($LASTEXITCODE -ne 0) { throw 'No se pudieron instalar las dependencias de compilacion.' }

$Dist = Join-Path $ProjectRoot 'dist'
$Build = Join-Path $ProjectRoot 'build'
Remove-Item $Dist,$Build -Recurse -Force -ErrorAction SilentlyContinue

& $VenvPython -m PyInstaller --noconfirm --clean --windowed --name Pintapp --onedir --collect-all mediapipe --collect-all cv2 --collect-all PIL --hidden-import=mediapipe.tasks.python --hidden-import=mediapipe.tasks.python.vision --add-data 'frontend\img;frontend\img' --exclude-module=mediapipe.tasks.python.test frontend\main.py
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller no pudo generar la aplicacion.' }

$Iscc = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if ($Iscc) { $IsccPath = $Iscc.Source } else {
    $Candidates = @((Join-Path $env:LOCALAPPDATA 'Programs\Inno Setup 6\ISCC.exe'),(Join-Path $env:ProgramFiles 'Inno Setup 6\ISCC.exe'),(Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 6\ISCC.exe'))
    $IsccPath = $Candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
}
if (-not $IsccPath) {
    Write-Warning 'La aplicacion ya fue compilada. Falta Inno Setup 6 para generar Pintapp_Setup.exe.'
    Write-Host 'Instale Inno Setup 6 y ejecute nuevamente installer\build.ps1.'
    exit 0
}

& $IsccPath (Join-Path $PSScriptRoot 'Pintapp.iss')
if ($LASTEXITCODE -ne 0) { throw 'Inno Setup no pudo generar el instalador.' }
Write-Host 'Compilacion terminada. Revise dist-installer\Pintapp_Setup.exe' -ForegroundColor Green
