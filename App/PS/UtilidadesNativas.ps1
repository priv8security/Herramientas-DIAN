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
    $oProc = Start-Process -FilePath $oCert -ArgumentList @(
        "-urlcache", "-split", "-f", $Url, $Destino
    ) -Wait -PassThru -WindowStyle Hidden
    if ($null -eq $oProc -or $oProc.ExitCode -ne 0) {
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

# Si no hay admin, relanza este script con UAC (una vez). Sale con el código del hijo elevado.
function Relanzar-ScriptComoAdministradorSiHaceFalta {
    param(
        [string]$MarcadorEnv = "DIAN_SCRIPT_ELEVADO",
        [string[]]$ArgumentosExtra = @()
    )
    if ((Get-Item -Path "Env:$MarcadorEnv" -ErrorAction SilentlyContinue).Value -eq "1") {
        return
    }
    if (Test-SesionAdministrador) { return }

    Set-Item -Path "Env:$MarcadorEnv" -Value "1"
    $oPs = Ruta-PowerShellWindows
    $oArgs = @(
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        $PSCommandPath
    ) + $ArgumentosExtra

    Write-Host ""
    Write-Host "Se necesitan permisos de administrador (UAC) para instalar Python/Git," -ForegroundColor Cyan
    Write-Host "registrar pywin32 y guardar caché en App\PS\CacheInstaladores." -ForegroundColor Cyan
    Write-Host "Acepte el aviso de Windows para continuar Check.bat." -ForegroundColor Cyan
    Write-Host ""

    $oProc = $null
    try {
        $oProc = Start-Process -FilePath $oPs -ArgumentList $oArgs -Verb RunAs -Wait -PassThru -ErrorAction Stop
    } catch {
        Write-Host "[AVISO] No se pudo elevar (UAC cancelado o denegado). Puede aparecer «Acceso denegado» en caché o pip." -ForegroundColor Yellow
        return
    }
    if (-not $oProc) {
        Write-Host "[AVISO] UAC no completado. Continuando sin permisos de administrador." -ForegroundColor Yellow
        return
    }
    $oCod = if ($null -ne $oProc.ExitCode) { $oProc.ExitCode } else { 1 }
    exit $oCod
}