# Rutas del proyecto cuando los scripts viven en App/PS
$script:DianPs = $PSScriptRoot
$script:DianApp = Split-Path -Parent $PSScriptRoot
$script:DianRaiz = Split-Path -Parent $script:DianApp
$script:DianVbs = Join-Path $script:DianApp "VBS"
$script:DianDb = Join-Path $script:DianApp "DB"