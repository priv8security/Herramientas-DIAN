# Ejecución completa de Check (ComprobarEntorno) en esta ventana, con pause al final.
param(
    [Parameter(Mandatory = $true)][string]$CarpetaRaiz,
    [switch]$SinPausa
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "_Rutas.ps1")
. (Join-Path $PSScriptRoot "UtilidadesNativas.ps1")

$oRaiz = [System.IO.Path]::GetFullPath($CarpetaRaiz)
Set-Location -LiteralPath $oRaiz

$oPs1 = Join-Path $oRaiz "App\PS\ComprobarEntorno.ps1"
if (-not (Test-Path -LiteralPath $oPs1)) {
    Write-Host "[ERROR] No se encuentra ComprobarEntorno.ps1" -ForegroundColor Red
    Write-Host "        $oPs1"
    Read-Host "Pulse Enter para cerrar"
    exit 1
}

Write-Host ""
Write-Host "==============================================="
Write-Host " Herramientas DIAN - Check.bat"
Write-Host " Python, pip, Git, .env y cache."
Write-Host "==============================================="
if (Test-SesionAdministrador) {
    Write-Host "Sesión: administrador (UAC)." -ForegroundColor Green
} else {
    Write-Host "[AVISO] Sin administrador; puede fallar caché o instalación." -ForegroundColor Yellow
}
Write-Host "Carpeta: $oRaiz"
Write-Host ""

$oPs = Ruta-PowerShellWindows
$oArgs = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $oPs1, "-ModoConsola")
& $oPs @oArgs
$oCod = Obtener-CodigoSalidaNativo

Write-Host ""
if ($oCod -eq 0) {
    Write-Host "[Check.bat] Comprobacion terminada correctamente." -ForegroundColor Green
} else {
    Write-Host "[Check.bat] Comprobacion con errores. Codigo: $oCod" -ForegroundColor Red
}

if (-not $SinPausa) {
    Read-Host "Pulse Enter para cerrar"
}
exit $oCod