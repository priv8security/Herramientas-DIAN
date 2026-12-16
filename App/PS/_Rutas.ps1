# Rutas del proyecto: scripts en App/PS o de arranque en la raiz (junto a Install.bat).
$oNombreCarpeta = Split-Path -Leaf $PSScriptRoot
if ($oNombreCarpeta -eq "PS") {
    $script:DianPs = $PSScriptRoot
    $script:DianApp = Split-Path -Parent $PSScriptRoot
    $script:DianRaiz = Split-Path -Parent $script:DianApp
} else {
    $script:DianRaiz = $PSScriptRoot
    $script:DianApp = Join-Path $script:DianRaiz "App"
    $script:DianPs = Join-Path $script:DianApp "PS"
}
$script:DianVbs = Join-Path $script:DianApp "VBS"
$script:DianDb = Join-Path $script:DianApp "DB"
