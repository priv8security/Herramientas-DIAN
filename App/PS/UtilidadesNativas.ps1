# Utilidades solo con componentes de Windows (Win8+): certutil, System.Net.WebClient,
# Windows PowerShell en %SystemRoot%\System32\... (sin winget, sin pwsh 7, sin modulos externos).

function Habilitar-TlsParaDescargasHttp {
    $oFlags = 0
    foreach ($oNombre in @("Tls", "Tls11", "Tls12")) {
        try {
            $oTipo = [enum]::Parse([type][Net.SecurityProtocolType], $oNombre)
            $oFlags = $oFlags -bor [int]$oTipo
        } catch { }
    }
    if ($oFlags -ne 0) {
        try {
            [Net.ServicePointManager]::SecurityProtocol = $oFlags
        } catch { }
    }
}

function Obtener-CodigoSalidaNativo {
    if ($PSVersionTable.PSVersion.Major -ge 4) {
        return $LASTEXITCODE
    }
    if ($?) { return 0 }
    return 1
}

function Ruta-PowerShellWindows {
    $oPs = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"
    if (Test-Path -LiteralPath $oPs) {
        return $oPs
    }
    $oCmd = Get-Command powershell.exe -ErrorAction SilentlyContinue
    if ($oCmd -and $oCmd.Source) {
        return $oCmd.Source
    }
    return "powershell.exe"
}

function Ruta-Certutil {
    $oExe = Join-Path $env:SystemRoot "System32\certutil.exe"
    if (Test-Path -LiteralPath $oExe) {
        return $oExe
    }
    return $null
}

function Descargar-ArchivoHttpCertutil {
    param(
        [Parameter(Mandatory = $true)][string]$Url,
        [Parameter(Mandatory = $true)][string]$Destino
    )
    $oCert = Ruta-Certutil
    if (-not $oCert) {
        return $false
    }
    $oCarpeta = Split-Path -Parent $Destino
    if ($oCarpeta -and -not (Test-Path -LiteralPath $oCarpeta)) {
        New-Item -ItemType Directory -Force -Path $oCarpeta | Out-Null
    }
    if (Test-Path -LiteralPath $Destino) {
        Remove-Item -LiteralPath $Destino -Force -ErrorAction SilentlyContinue
    }
    try {
        $oProc = Start-Process -FilePath $oCert -ArgumentList @(
            "-urlcache", "-split", "-f", $Url, $Destino
        ) -Wait -PassThru -WindowStyle Hidden -ErrorAction Stop
        if ($null -eq $oProc -or $oProc.ExitCode -ne 0) {
            return $false
        }
    } catch {
        return $false
    }
    return (Test-Path -LiteralPath $Destino)
}

function Descargar-ArchivoHttp {
    param(
        [Parameter(Mandatory = $true)][string]$Url,
        [Parameter(Mandatory = $true)][string]$Destino
    )
    $oCarpeta = Split-Path -Parent $Destino
    if ($oCarpeta -and -not (Test-Path -LiteralPath $oCarpeta)) {
        New-Item -ItemType Directory -Force -Path $oCarpeta | Out-Null
    }
    if (Descargar-ArchivoHttpCertutil -Url $Url -Destino $Destino) {
        return
    }
    Habilitar-TlsParaDescargasHttp
    $oCliente = New-Object System.Net.WebClient
    try {
        $oCliente.UseDefaultCredentials = $true
        [void]$oCliente.Headers.Add("User-Agent", "ConsultaTercerosDIAN/1.0")
        $oCliente.DownloadFile($Url, $Destino)
    } finally {
        $oCliente.Dispose()
    }
    if (-not (Test-Path -LiteralPath $Destino)) {
        throw "No se creo el archivo descargado."
    }
}

function Invocar-ScriptPowerShellHijo {
    param(
        [Parameter(Mandatory = $true)][string]$RutaScript,
        [string[]]$ArgumentosExtra = @()
    )
    $oPs = Ruta-PowerShellWindows
    $oArgs = @(
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        $RutaScript
    ) + $ArgumentosExtra
    & $oPs @oArgs
    return (Obtener-CodigoSalidaNativo)
}

function Test-SesionAdministrador {
    $oId = [Security.Principal.WindowsIdentity]::GetCurrent()
    $oPrincipal = New-Object Security.Principal.WindowsPrincipal($oId)
    return $oPrincipal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Normalizar-CodigoSalidaProceso {
    param([System.Diagnostics.Process]$Proceso)
    if ($null -eq $Proceso) { return 1 }
    $oCod = $Proceso.ExitCode
    if ($null -eq $oCod) { return 1 }
    if ($oCod -lt 0) { return 1 }
    if ($oCod -gt 255) { return ($oCod -band 0xFF) }
    return [int]$oCod
}

function Asegurar-TipoFocoConsola {
    if ("DianConsolaFocus" -as [type]) { return }
    Add-Type @"
using System;
using System.Diagnostics;
using System.Runtime.InteropServices;
public class DianConsolaFocus {
    [DllImport("kernel32.dll")] public static extern IntPtr GetConsoleWindow();
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll", SetLastError = true)] public static extern bool AllowSetForegroundWindow(int dwProcessId);
}
"@ -ErrorAction Stop
}

function Focalizar-VentanaConsola {
    try {
        Asegurar-TipoFocoConsola
        [void][DianConsolaFocus]::AllowSetForegroundWindow([Diagnostics.Process]::GetCurrentProcess().Id)
        $oHwnd = [DianConsolaFocus]::GetConsoleWindow()
        if ($oHwnd -eq [IntPtr]::Zero) { return }
        [void][DianConsolaFocus]::ShowWindow($oHwnd, 9)
        Start-Sleep -Milliseconds 80
        [void][DianConsolaFocus]::SetForegroundWindow($oHwnd)
    } catch {
        # Sin ventana de consola (Hidden, GUI, etc.).
    }
}

function Maximizar-VentanaConsola {
    try {
        Asegurar-TipoFocoConsola
        [void][DianConsolaFocus]::AllowSetForegroundWindow([Diagnostics.Process]::GetCurrentProcess().Id)
        $oHwnd = [DianConsolaFocus]::GetConsoleWindow()
        if ($oHwnd -eq [IntPtr]::Zero) { return }
        [void][DianConsolaFocus]::ShowWindow($oHwnd, 3)
        Start-Sleep -Milliseconds 80
        [void][DianConsolaFocus]::SetForegroundWindow($oHwnd)
    } catch { }
}

function Pausa-Consola {
    param(
        [string]$Mensaje = "Pulse Enter para cerrar"
    )
    Focalizar-VentanaConsola
    Read-Host $Mensaje
}
