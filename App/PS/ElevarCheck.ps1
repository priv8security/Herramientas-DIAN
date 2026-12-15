# Abre Check.bat elevado (UAC) en una ventana de consola visible; el check corre ahi con pause al final.
param(
    [Parameter(Mandatory = $true)][string]$RutaCheckBat,
    [Parameter(Mandatory = $true)][string]$CarpetaRaiz
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "UtilidadesNativas.ps1")

$oBat = [System.IO.Path]::GetFullPath($RutaCheckBat)
$oDir = [System.IO.Path]::GetFullPath($CarpetaRaiz)

if (-not (Test-Path -LiteralPath $oBat)) {
    Write-Host "No se encuentra Check.bat: $oBat" -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "Se necesitan permisos de administrador (UAC) para instalar Python/Git," -ForegroundColor Cyan
Write-Host "registrar pywin32 y guardar caché en App\PS\CacheInstaladores." -ForegroundColor Cyan
Write-Host "Acepte el aviso de Windows. Se abrira otra ventana con el proceso completo." -ForegroundColor Cyan
Write-Host ""

$oProc = $null
try {
    $oProc = Start-Process -FilePath $oBat -ArgumentList @("_run") -WorkingDirectory $oDir -Verb RunAs -Wait -PassThru -ErrorAction Stop
} catch {
    Write-Host "[ERROR] UAC cancelado o denegado. Ejecute Check.bat de nuevo y acepte el permiso." -ForegroundColor Red
    exit 1
}

exit (Normalizar-CodigoSalidaProceso -Proceso $oProc)