# Tras publicar: devuelve CheckForUpdates.txt local (SI / versión instalada en este PC).
$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "UtilidadesNativas.ps1")
Maximizar-VentanaConsola
. (Join-Path $PSScriptRoot "_Rutas.ps1")
$oRaiz = $script:DianRaiz
$oArchivo = Join-Path $oRaiz "CheckForUpdates.txt"
$oRespaldo = Join-Path $PSScriptRoot ".checkforupdates_local.bak"
if (-not (Test-Path -LiteralPath $oRespaldo)) { exit 0 }
Copy-Item -LiteralPath $oRespaldo -Destination $oArchivo -Force
Remove-Item -LiteralPath $oRespaldo -Force -ErrorAction SilentlyContinue
