# Git: delega en Install.ps1 (-SoloGit). La lógica vive solo en Install.ps1.
param(
    [switch]$ModoConsola,
    [switch]$SinPausa
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "UtilidadesNativas.ps1")
if ($ModoConsola) {
    Maximizar-VentanaConsola
}
. (Join-Path $PSScriptRoot "_Rutas.ps1")

$oInstall = Join-Path $PSScriptRoot "Install.ps1"
if (-not (Test-Path -LiteralPath $oInstall)) {
    Write-Host "[FALTA] App\PS\Install.ps1"
    exit 1
}

$env:DIAN_INSTALAR_BYPASS = "1"
$oPs = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"
if (-not (Test-Path -LiteralPath $oPs)) {
    $oPs = "powershell.exe"
}

$oArgs = @(
    "-NoProfile",
    "-ExecutionPolicy",
    "Bypass",
    "-File",
    $oInstall,
    "-SoloGit"
)
if ($ModoConsola) {
    $oArgs += "-ModoConsola"
}
if ($SinPausa) {
    $oArgs += "-SinPausa"
}

& $oPs @oArgs
exit $(if ($null -ne $LASTEXITCODE) { $LASTEXITCODE } else { 0 })
