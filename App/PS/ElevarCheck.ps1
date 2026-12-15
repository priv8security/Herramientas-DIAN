# Pide UAC y abre EjecutarCheckAdmin.ps1 en una ventana de consola nueva (visible).
param(
    [Parameter(Mandatory = $true)][string]$CarpetaRaiz
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "UtilidadesNativas.ps1")

$oDir = [System.IO.Path]::GetFullPath($CarpetaRaiz)
$oWrapper = Join-Path $PSScriptRoot "EjecutarCheckAdmin.ps1"

if (-not (Test-Path -LiteralPath $oWrapper)) {
    Write-Host "[ERROR] Falta EjecutarCheckAdmin.ps1 en App\PS" -ForegroundColor Red
    exit 1
}

if (Test-SesionAdministrador) {
    & $oWrapper -CarpetaRaiz $oDir
    exit $LASTEXITCODE
}

Write-Host ""
Write-Host "Se necesita permiso de administrador (UAC) para Python, Git, pywin32 y caché." -ForegroundColor Cyan
Write-Host "Acepte UAC: se abrira una ventana con todo el proceso de Check." -ForegroundColor Cyan
Write-Host ""

$oPs = Ruta-PowerShellWindows
$oArgs = @(
    "-NoProfile",
    "-ExecutionPolicy",
    "Bypass",
    "-File",
    $oWrapper,
    "-CarpetaRaiz",
    $oDir
)

$oProc = $null
try {
    $oProc = Start-Process -FilePath $oPs -ArgumentList $oArgs -WorkingDirectory $oDir -Verb RunAs -Wait -PassThru -ErrorAction Stop
} catch {
    Write-Host "[ERROR] UAC cancelado. Vuelva a ejecutar Check.bat y acepte el permiso." -ForegroundColor Red
    Read-Host "Pulse Enter para cerrar"
    exit 1
}

exit (Normalizar-CodigoSalidaProceso -Proceso $oProc)