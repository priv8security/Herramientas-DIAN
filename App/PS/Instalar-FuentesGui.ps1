# Descarga fa-solid-900.ttf y la registra para el usuario actual (GUI tkinter).

function Notificar-CambioFuentesWindows {
    try {
        Add-Type @"
using System;
using System.Runtime.InteropServices;
public class DianNotificarFuentes {
    [DllImport("user32.dll", CharSet=CharSet.Auto)]
    public static extern IntPtr SendMessageTimeout(
        IntPtr hWnd, int Msg, IntPtr wParam, string lParam,
        int fuFlags, int uTimeout, out IntPtr lpdwResult);
}
"@ -ErrorAction Stop
        $oNulo = [IntPtr]::Zero
        [void][DianNotificarFuentes]::SendMessageTimeout(
            [IntPtr]0xffff, 0x001D, [IntPtr]::Zero, "Font capture", 0, 2000, [ref]$oNulo)
    } catch {
        # Sin notificación al shell no impide usar la fuente por ruta en tkinter.
    }
}

function Instalar-FuentesInterfazGui {
    param(
        [Parameter(Mandatory = $true)][string]$CarpetaRaiz
    )

    $oRaiz = [System.IO.Path]::GetFullPath($CarpetaRaiz)
    $oPs = Join-Path $oRaiz "App\PS"
    if (-not (Test-Path -LiteralPath $oPs)) {
        Write-Host "[AVISO] No se encontró App\PS; se omiten fuentes de la interfaz." -ForegroundColor Yellow
        return
    }

    . (Join-Path $oPs "_ConfigEntorno.ps1")
    if (-not (Get-Command Descargar-ArchivoHttp -ErrorAction SilentlyContinue)) {
        . (Join-Path $oPs "UtilidadesNativas.ps1")
    }

    $oNombre = "fa-solid-900.ttf"
    $oCarpetaProyecto = Join-Path $oRaiz "App\fonts"
    $oCarpetaCache = Join-Path $oPs "CacheInstaladores\fonts"
    $oRutaDestino = Join-Path $oCarpetaProyecto $oNombre
    $oRutaCache = Join-Path $oCarpetaCache $oNombre
    $oTamMinimo = 120000

    foreach ($oDir in @($oCarpetaProyecto, $oCarpetaCache)) {
        if (-not (Test-Path -LiteralPath $oDir)) {
            New-Item -ItemType Directory -Force -Path $oDir | Out-Null
        }
    }

    $oNecesitaDescarga = $true
    if ((Test-Path -LiteralPath $oRutaDestino) -and (Get-Item -LiteralPath $oRutaDestino).Length -ge $oTamMinimo) {
        $oNecesitaDescarga = $false
    }
    if ($oNecesitaDescarga -and (Test-Path -LiteralPath $oRutaCache) -and (Get-Item -LiteralPath $oRutaCache).Length -ge $oTamMinimo) {
        Copy-Item -LiteralPath $oRutaCache -Destination $oRutaDestino -Force
        $oNecesitaDescarga = $false
    }
    if ($oNecesitaDescarga) {
        Write-Host "Descargando Font Awesome (iconos de la ventana)..."
        Descargar-ArchivoHttp -Url $script:DianUrlFuenteFaSolid -Destino $oRutaCache
        if (-not (Test-Path -LiteralPath $oRutaCache) -or (Get-Item -LiteralPath $oRutaCache).Length -lt $oTamMinimo) {
            throw "No se pudo descargar $oNombre desde el repositorio configurado."
        }
        Copy-Item -LiteralPath $oRutaCache -Destination $oRutaDestino -Force
    }

    $oCarpetaUsuario = Join-Path $env:LOCALAPPDATA "Microsoft\Windows\Fonts"
    if (-not (Test-Path -LiteralPath $oCarpetaUsuario)) {
        New-Item -ItemType Directory -Force -Path $oCarpetaUsuario | Out-Null
    }
    $oRutaUsuario = Join-Path $oCarpetaUsuario $oNombre
    Copy-Item -LiteralPath $oRutaDestino -Destination $oRutaUsuario -Force

    $oRegistro = "HKCU:\Software\Microsoft\Windows NT\CurrentVersion\Fonts"
    if (-not (Test-Path -LiteralPath $oRegistro)) {
        New-Item -Path $oRegistro -Force | Out-Null
    }
    $oClaveReg = "$oNombre (TrueType)"
    $oValorReg = [System.IO.Path]::GetFullPath($oRutaUsuario)
    New-ItemProperty -Path $oRegistro -Name $oClaveReg -Value $oValorReg -PropertyType String -Force | Out-Null

    Notificar-CambioFuentesWindows
    Write-Host "[OK]   Fuente Font Awesome instalada para este usuario." -ForegroundColor Green
}