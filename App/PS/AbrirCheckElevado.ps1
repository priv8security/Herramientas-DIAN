# Abre Check.bat _run en cmd.exe elevado (ventana de consola visible).
param(
    [Parameter(Mandatory = $true)][string]$RutaBat,
    [Parameter(Mandatory = $true)][string]$Carpeta
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "UtilidadesNativas.ps1")

$oBat = [System.IO.Path]::GetFullPath($RutaBat)
$oDir = [System.IO.Path]::GetFullPath($Carpeta)
$oCmd = $env:ComSpec
if (-not $oCmd) {
    $oCmd = Join-Path $env:SystemRoot "System32\cmd.exe"
}

if (-not (Test-Path -LiteralPath $oBat)) {
    Write-Host "[ERROR] No se encuentra Check.bat: $oBat" -ForegroundColor Red
    exit 1
}

# call + _run en la misma ventana cmd elevada (los .bat con Start-Process pierden argumentos).
$oLinea = 'cd /d "' + $oDir + '" & call "' + $oBat + '" _run'

$oProc = $null
try {
    $oProc = Start-Process -FilePath $oCmd -ArgumentList @("/c", $oLinea) -WorkingDirectory $oDir -Verb RunAs -Wait -PassThru -WindowStyle Maximized -ErrorAction Stop
} catch {
    Write-Host ""
    Write-Host "[ERROR] UAC cancelado o denegado." -ForegroundColor Red
    Write-Host "Vuelva a ejecutar Check.bat y pulse Si en el aviso de Windows." -ForegroundColor Yellow
    exit 1
}

exit (Normalizar-CodigoSalidaProceso -Proceso $oProc)
