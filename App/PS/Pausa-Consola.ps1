# Trae la consola al frente y espera Enter (evita que pause/Read-Host no reciba teclas).
param(
    [string]$Mensaje = "Pulse Enter para cerrar"
)
$ErrorActionPreference = "SilentlyContinue"
. (Join-Path $PSScriptRoot "UtilidadesNativas.ps1")
Pausa-Consola -Mensaje $Mensaje