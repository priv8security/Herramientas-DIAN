# Relanza Check.bat elevado (UAC). Evita códigos negativos (-196608) en cmd.
param(
    [Parameter(Mandatory = $true)][string]$RutaCheckBat
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "UtilidadesNativas.ps1")

if (-not (Test-Path -LiteralPath $RutaCheckBat)) {
    Write-Host "No se encuentra Check.bat: $RutaCheckBat" -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "Se necesitan permisos de administrador (UAC) para instalar Python/Git," -ForegroundColor Cyan
Write-Host "registrar pywin32 y guardar caché en App\PS\CacheInstaladores." -ForegroundColor Cyan
Write-Host "Acepte el aviso de Windows para continuar." -ForegroundColor Cyan
Write-Host ""

$oProc = $null
try {
    $oProc = Start-Process -FilePath $RutaCheckBat -ArgumentList @("_elev") -Verb RunAs -Wait -PassThru -ErrorAction Stop
} catch {
    Write-Host "[ERROR] UAC cancelado o denegado. Ejecute Check.bat de nuevo y acepte el permiso." -ForegroundColor Red
    exit 1
}

$oCod = Normalizar-CodigoSalidaProceso -Proceso $oProc
if ($oCod -ne 0) {
    exit $oCod
}
exit 0