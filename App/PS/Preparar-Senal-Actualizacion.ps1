# Antes de publicar: respalda CheckForUpdates.txt local y escribe vX.Y.Z para GitHub.
$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "UtilidadesNativas.ps1")
Maximizar-VentanaConsola
. (Join-Path $PSScriptRoot "_Rutas.ps1")
$oRaiz = $script:DianRaiz
$oArchivo = Join-Path $oRaiz "CheckForUpdates.txt"
$oRespaldo = Join-Path $PSScriptRoot ".checkforupdates_local.bak"
$oGit = "C:\Program Files\Git\cmd\git.exe"
if (-not (Test-Path -LiteralPath $oGit)) {
    $oCmd = Get-Command git -ErrorAction SilentlyContinue
    if ($oCmd -and $oCmd.Source) { $oGit = $oCmd.Source }
    else { throw "No se encuentra git.exe." }
}

function Get-VersionDesdeTextoSenal {
    param([string]$Texto)
    if (-not $Texto) { return $null }
    foreach ($oLinea in ($Texto -split "`r?`n")) {
        $oLinea = $oLinea.Trim()
        if (-not $oLinea -or $oLinea.StartsWith("#")) { continue }
        if ($oLinea -match '^(?:UPDATE|OK)\|v?(.+)$') {
            return $Matches[1].Trim()
        }
        if ($oLinea -match '^v?(\d+(?:\.\d+)*)$') {
            return $Matches[1].Trim()
        }
    }
    return $null
}

function Bump-PatchVersion {
    param([string]$Version)
    $oLimpia = ($Version -replace '^v', '').Trim()
    if (-not $oLimpia) { $oLimpia = "1.0.0" }
    $oPartes = @($oLimpia -split '\.')
    while ($oPartes.Count -lt 3) { $oPartes += "0" }
    $oPartes[2] = [string]([int]$oPartes[2] + 1)
    return ($oPartes[0..2] -join ".")
}

Set-Location -LiteralPath $oRaiz
if (Test-Path -LiteralPath $oArchivo) {
    Copy-Item -LiteralPath $oArchivo -Destination $oRespaldo -Force
}

$oTextoRemoto = ""
& $oGit show "HEAD:CheckForUpdates.txt" 2>$null | ForEach-Object { $oTextoRemoto += $_ + "`n" }
$oVersionBase = Get-VersionDesdeTextoSenal $oTextoRemoto
if (-not $oVersionBase) { $oVersionBase = "1.0.0" }
$oNueva = Bump-PatchVersion $oVersionBase
$oSenal = "v$oNueva"
[System.IO.File]::WriteAllText($oArchivo, "$oSenal`n", [System.Text.UTF8Encoding]::new($false))
$oMsg = Join-Path $oRaiz "git-commit-msg.txt"
if (-not (Test-Path -LiteralPath $oMsg)) {
    Set-Content -LiteralPath $oMsg -Value "Publica version $oSenal en CheckForUpdates.txt." -Encoding UTF8
}
Write-Output $oSenal
