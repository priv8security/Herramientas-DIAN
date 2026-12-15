# Eleva y ejecuta ComprobarEntorno.ps1 (UAC). No relanza Check.bat (evita rutas rotas en cmd).
param(
    [Parameter(Mandatory = $true)][string]$RutaComprobar
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "UtilidadesNativas.ps1")

$oPs1 = [System.IO.Path]::GetFullPath($RutaComprobar)
if (-not (Test-Path -LiteralPath $oPs1)) {
    Write-Host "No se encuentra ComprobarEntorno.ps1: $oPs1" -ForegroundColor Red
    exit 1
}

$oPs = Ruta-PowerShellWindows
$oArgs = @(
    "-NoProfile",
    "-ExecutionPolicy",
    "Bypass",
    "-File",
    $oPs1,
    "-ModoConsola"
)

Write-Host ""
Write-Host "Se necesitan permisos de administrador (UAC) para instalar Python/Git," -ForegroundColor Cyan
Write-Host "registrar pywin32 y guardar caché en App\PS\CacheInstaladores." -ForegroundColor Cyan
Write-Host "Acepte el aviso de Windows para continuar." -ForegroundColor Cyan
Write-Host ""

$oProc = $null
try {
    $oProc = Start-Process -FilePath $oPs -ArgumentList $oArgs -Verb RunAs -Wait -PassThru -ErrorAction Stop
} catch {
    Write-Host "[ERROR] UAC cancelado o denegado. Ejecute Check.bat de nuevo y acepte el permiso." -ForegroundColor Red
    exit 1
}

exit (Normalizar-CodigoSalidaProceso -Proceso $oProc)