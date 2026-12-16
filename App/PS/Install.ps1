# Herramientas DIAN - Instalador autocontenido. Un solo ps1 para el cliente.
# Incluye Git incorporado. Check.bat usa -SoloGit via AsegurarGit.ps1.
# Win8+: PowerShell 5.1, certutil, WebClient, Git for Windows.
param(
    [switch]$ModoConsola,
    [switch]$SinConfirmacion,
    [switch]$SoloGit,
    [switch]$SinPausa
)

$ErrorActionPreference = "Stop"

# --- Utilidades HTTP / PowerShell (incorporadas; antes UtilidadesNativas.ps1) ---

function Habilitar-TlsParaDescargasHttp {
    $oFlags = 0
    foreach ($oNombre in @("Tls", "Tls11", "Tls12")) {
        try {
            $oTipo = [enum]::Parse([type][Net.SecurityProtocolType], $oNombre)
            $oFlags = $oFlags -bor [int]$oTipo
        } catch { }
    }
    if ($oFlags -ne 0) {
        try { [Net.ServicePointManager]::SecurityProtocol = $oFlags } catch { }
    }
}

function Ruta-PowerShellWindows {
    $oPs = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"
    if (Test-Path -LiteralPath $oPs) { return $oPs }
    $oCmd = Get-Command powershell.exe -ErrorAction SilentlyContinue
    if ($oCmd -and $oCmd.Source) { return $oCmd.Source }
    return "powershell.exe"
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
    } catch { }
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
    param([string]$Mensaje = "Pulse Enter para cerrar")
    Focalizar-VentanaConsola
    Read-Host $Mensaje
}

function Ruta-Certutil {
    $oExe = Join-Path $env:SystemRoot "System32\certutil.exe"
    if (Test-Path -LiteralPath $oExe) { return $oExe }
    return $null
}

function Descargar-ArchivoHttpCertutil {
    param(
        [Parameter(Mandatory = $true)][string]$Url,
        [Parameter(Mandatory = $true)][string]$Destino
    )
    $oCert = Ruta-Certutil
    if (-not $oCert) { return $false }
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
        if ($null -eq $oProc -or $oProc.ExitCode -ne 0) { return $false }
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
    if (Descargar-ArchivoHttpCertutil -Url $Url -Destino $Destino) { return }
    Habilitar-TlsParaDescargasHttp
    $oCliente = New-Object System.Net.WebClient
    try {
        $oCliente.UseDefaultCredentials = $true
        [void]$oCliente.Headers.Add("User-Agent", "HerramientasDIAN/1.0")
        $oCliente.DownloadFile($Url, $Destino)
    } finally {
        $oCliente.Dispose()
    }
    if (-not (Test-Path -LiteralPath $Destino)) {
        throw "No se creo el archivo descargado."
    }
}

function Inicializar-RutasProyecto {
    if ((Split-Path -Leaf $PSScriptRoot) -eq "PS") {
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
}

function Relanzar-ConBypassSiHaceFalta {
    if ($env:DIAN_INSTALAR_BYPASS -eq "1") { return }
    $oPol = "Restricted"
    try { $oPol = Get-ExecutionPolicy -Scope Process } catch { }
    if ($oPol -eq "Bypass") { return }

    if (-not $SinConfirmacion) {
        Add-Type -AssemblyName System.Windows.Forms | Out-Null
        $oR = [System.Windows.Forms.MessageBox]::Show(
            "Para instalar hace falta autorizar la ejecución del script en esta ventana." + [char]10 + [char]10 +
            "Se volverá a abrir con los permisos necesarios (sin cambiar la política del equipo)." + [char]10 + [char]10 +
            "Si falta Git, Windows pedirá también permiso de administrador (UAC)." + [char]10 + [char]10 +
            "¿Continuar?",
            "Herramientas DIAN  - Instalar",
            [System.Windows.Forms.MessageBoxButtons]::YesNo,
            [System.Windows.Forms.MessageBoxIcon]::Shield
        )
        if ($oR -ne [System.Windows.Forms.DialogResult]::Yes) { exit 0 }
    }

    $env:DIAN_INSTALAR_BYPASS = "1"
    $oPs = Ruta-PowerShellWindows
    $oArgs = @(
        "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Maximized",
        "-File", $PSCommandPath
    )
    if ($ModoConsola) { $oArgs += "-ModoConsola" }
    if ($SinConfirmacion) { $oArgs += "-SinConfirmacion" }
    if ($SoloGit) { $oArgs += "-SoloGit" }
    if ($SinPausa) { $oArgs += "-SinPausa" }
    $oProc = Start-Process -FilePath $oPs -ArgumentList $oArgs -Wait -PassThru
    exit $(if ($null -ne $oProc.ExitCode) { $oProc.ExitCode } else { 0 })
}

Relanzar-ConBypassSiHaceFalta

try {
    if ($PSCommandPath) {
        Unblock-File -LiteralPath $PSCommandPath -ErrorAction SilentlyContinue
    }
} catch { }

Inicializar-RutasProyecto

$script:RepoUrl = "https://github.com/priv8security/Herramientas-DIAN.git"
$script:Branch = "main"
$script:VersionGit = "2.47.1.2"
$script:TagGit = "v2.47.1.windows.2"
$script:NombreInstaladorGit = "Git-$($script:VersionGit)-64-bit.exe"
$script:UrlInstaladorGit = "https://github.com/git-for-windows/git/releases/download/$($script:TagGit)/$($script:NombreInstaladorGit)"

$oDestino = [System.IO.Path]::GetFullPath($script:DianRaiz)
$script:oCacheDir = $null
$script:oInstaladorCache = $null

function CarpetaProyectoPresenteEnDisco {
    return Test-Path -LiteralPath (Join-Path $script:DianApp "ConsultaTerceros.py")
}

function Resolver-RutasCacheGit {
    if (CarpetaProyectoPresenteEnDisco) {
        $script:oCacheDir = Join-Path $script:DianPs "CacheInstaladores"
    } else {
        $script:oCacheDir = Join-Path $env:TEMP "HerramientasDIANInstalar\CacheInstaladores"
    }
    New-Item -ItemType Directory -Force -Path $script:oCacheDir | Out-Null
    $script:oInstaladorCache = Join-Path $script:oCacheDir $script:NombreInstaladorGit
}

function RutaCmdGitProyecto {
    return Join-Path $script:DianPs "asegurar_git.cmd"
}

function Escribir-Titulo {
    param([string]$Texto)
    Write-Host ""
    Write-Host "=== $Texto ===" -ForegroundColor Cyan
}

function Escribir-Aviso {
    param([string]$Texto)
    if ($ModoConsola) {
        Write-Host $Texto
    } else {
        Add-Type -AssemblyName System.Windows.Forms | Out-Null
        [System.Windows.Forms.MessageBox]::Show(
            $Texto,
            "Herramientas DIAN  - Instalar",
            [System.Windows.Forms.MessageBoxButtons]::OK,
            [System.Windows.Forms.MessageBoxIcon]::Information
        ) | Out-Null
    }
}

function Confirmar-InicioInstalacion {
    if ($SinConfirmacion) { return }
    $oTexto = @(
        "Se descargará Herramientas DIAN desde GitHub en esta carpeta."
        ""
        "Si falta Git, se instalará (Windows pedirá permiso UAC)."
        ""
        "¿Continuar?"
    ) -join "`n"
    if (-not (Preguntar-SiNo $oTexto)) { exit 0 }
}

function Preguntar-SiNo {
    param([string]$Texto)
    if ($ModoConsola) {
        Focalizar-VentanaConsola
        $oR = Read-Host "$Texto (s/n)"
        return $oR -match '^[sSyY]'
    }
    Add-Type -AssemblyName System.Windows.Forms | Out-Null
    $oRes = [System.Windows.Forms.MessageBox]::Show(
        $Texto,
        "Herramientas DIAN  - Instalar",
        [System.Windows.Forms.MessageBoxButtons]::YesNo,
        [System.Windows.Forms.MessageBoxIcon]::Question
    )
    return $oRes -eq [System.Windows.Forms.DialogResult]::Yes
}

function Actualizar-PathSesion {
    $oMachine = [System.Environment]::GetEnvironmentVariable("Path", "Machine")
    $oUser = [System.Environment]::GetEnvironmentVariable("Path", "User")
    if ($oMachine -and $oUser) { $env:Path = "$oMachine;$oUser" }
    elseif ($oMachine) { $env:Path = $oMachine }
    elseif ($oUser) { $env:Path = $oUser }
}

function Leer-GitDesdeCmd {
    $oCmdGit = RutaCmdGitProyecto
    if (-not (Test-Path -LiteralPath $oCmdGit)) { return $null }
    foreach ($oLinea in Get-Content -LiteralPath $oCmdGit -ErrorAction SilentlyContinue) {
        if ($oLinea -match '^\s*set\s+"DIAN_GIT=(.+)"\s*$') {
            $oExe = $Matches[1].Trim()
            if ($oExe -and (Test-Path -LiteralPath $oExe)) { return $oExe }
        }
    }
    return $null
}

function Buscar-Git {
    $oCandidatos = New-Object System.Collections.Generic.List[string]
    $oDesdeCmd = Leer-GitDesdeCmd
    if ($oDesdeCmd) { $oCandidatos.Add($oDesdeCmd) }
    $oCmd = Get-Command git -ErrorAction SilentlyContinue
    if ($oCmd -and $oCmd.Source -and (Test-Path -LiteralPath $oCmd.Source)) {
        $oCandidatos.Add($oCmd.Source)
    }
    foreach ($oRuta in @(
            "${env:ProgramFiles}\Git\cmd\git.exe",
            "${env:ProgramFiles(x86)}\Git\cmd\git.exe"
        )) {
        if ($oRuta -and (Test-Path -LiteralPath $oRuta)) { $oCandidatos.Add($oRuta) }
    }
    foreach ($oExe in $oCandidatos) {
        try {
            $oSalida = & $oExe --version 2>&1
            if ($oSalida -match "git version") { return $oExe }
        } catch { }
    }
    return $null
}

function Esperar-GitDisponible {
    for ($oIntento = 1; $oIntento -le 12; $oIntento++) {
        Actualizar-PathSesion
        $oExe = Buscar-Git
        if ($oExe) { return $oExe }
        Write-Host "Esperando a que Git quede disponible ($oIntento/12)..."
        Start-Sleep -Seconds 2
    }
    return $null
}

function Obtener-InstaladorGitEnDisco {
    Resolver-RutasCacheGit
    if ((Test-Path -LiteralPath $script:oInstaladorCache) -and ((Get-Item -LiteralPath $script:oInstaladorCache).Length -gt 5MB)) {
        return $script:oInstaladorCache
    }
    Write-Host "Descargando Git for Windows $($script:VersionGit) ..."
    Write-Host "  -> $($script:oInstaladorCache)"
    try {
        Descargar-ArchivoHttp -Url $script:UrlInstaladorGit -Destino $script:oInstaladorCache
    } catch {
        throw "No se pudo descargar Git: $($_.Exception.Message)"
    }
    return $script:oInstaladorCache
}

function Ejecutar-InstaladorGit {
    param([string]$RutaInstalador)
    Write-Host "Windows pedirá permiso (UAC) para instalar Git..."
    $oArgs = @(
        "/VERYSILENT", "/NORESTART", "/NOCANCEL", "/SP-",
        "/CLOSEAPPLICATIONS", "/RESTARTWINDOWS=0", "/SUPPRESSMSGBOXES"
    )
    $oProc = Start-Process -FilePath $RutaInstalador -ArgumentList $oArgs -Wait -PassThru -Verb RunAs
    if ($oProc.ExitCode -ne 0) {
        throw "La instalación de Git no se completó (código $($oProc.ExitCode))."
    }
}

function Asegurar-GitInstalado {
    Actualizar-PathSesion
    Resolver-RutasCacheGit
    $oGit = Buscar-Git
    if ($oGit) {
        Write-Host "[OK]   Git: $oGit" -ForegroundColor Green
        $oVer = & $oGit --version 2>$null
        if ($oVer) { Write-Host "       $oVer" }
        return $oGit
    }

    Write-Host "[FALTA] Git no está instalado." -ForegroundColor Yellow
    $oMensaje = @(
        "No se encontró Git en este equipo."
        ""
        "Es necesario para descargar Herramientas DIAN desde GitHub."
        ""
        "¿Desea descargarlo e instalarlo ahora?"
        "Windows pedirá permiso de administrador (UAC)."
    ) -join "`n"
    if (-not (Preguntar-SiNo $oMensaje)) {
        throw "Instalación cancelada: se requiere Git."
    }

    $oInstalador = Obtener-InstaladorGitEnDisco
    Ejecutar-InstaladorGit -RutaInstalador $oInstalador
    $oGit = Esperar-GitDisponible
    if (-not $oGit) {
        throw "Git sigue sin estar disponible. Cierra esta ventana, abre una terminal nueva y vuelve a ejecutar Install.bat."
    }
    return $oGit
}

function Respaldar-ArchivosCliente {
    param(
        [string]$Carpeta,
        [bool]$EsActualizacion = $false
    )
    $oMapa = @{}
    $oRelativas = @()
    if ($EsActualizacion) {
        $oRelativas = @("App\DB\TercerosDIAN.db")
    }
    foreach ($oRel in $oRelativas) {
        $oRuta = Join-Path $Carpeta $oRel
        if (-not (Test-Path -LiteralPath $oRuta)) { continue }
        $oTmp = [System.IO.Path]::GetTempFileName()
        Copy-Item -LiteralPath $oRuta -Destination $oTmp -Force
        $oMapa[$oRuta] = $oTmp
    }
    return $oMapa
}

function Restaurar-ArchivosCliente {
    param([hashtable]$Respaldos)
    foreach ($oPar in $Respaldos.GetEnumerator()) {
        $oDest = $oPar.Key
        $oTmp = $oPar.Value
        if (-not (Test-Path -LiteralPath $oTmp)) { continue }
        $oDir = Split-Path -Parent $oDest
        if ($oDir -and -not (Test-Path -LiteralPath $oDir)) {
            New-Item -ItemType Directory -Force -Path $oDir | Out-Null
        }
        Copy-Item -LiteralPath $oTmp -Destination $oDest -Force
        Remove-Item -LiteralPath $oTmp -Force -ErrorAction SilentlyContinue
    }
}

function Escribir-CmdRutasGit {
    param(
        [string]$GitExe,
        [string]$CarpetaPs
    )
    if (-not (CarpetaProyectoPresenteEnDisco)) {
        return
    }
    if (-not (Test-Path -LiteralPath $CarpetaPs)) {
        New-Item -ItemType Directory -Force -Path $CarpetaPs | Out-Null
    }
    $oCmd = Join-Path $CarpetaPs "asegurar_git.cmd"
    $oGit = $GitExe -replace '"', '""'
    @"
@echo off
set "DIAN_GIT=$oGit"
"@ | Set-Content -LiteralPath $oCmd -Encoding ASCII
}

function Eliminar-ArchivosSoloDesarrollo {
    param([string]$CarpetaRaiz)
    $oPublicar = Join-Path $CarpetaRaiz "Publicar-Main.bat"
    if (Test-Path -LiteralPath $oPublicar) {
        Remove-Item -LiteralPath $oPublicar -Force -ErrorAction SilentlyContinue
    }
}

function Eliminar-InstaladorArranque {
    param([string]$CarpetaRaiz)
    # Solo instalador de arranque en la raiz (no App\PS\Install.ps1 del repositorio).
    $oPs1Raiz = [System.IO.Path]::GetFullPath((Join-Path $CarpetaRaiz "Install.ps1"))
    $oBatRaiz = [System.IO.Path]::GetFullPath((Join-Path $CarpetaRaiz "Install.bat"))
    $oScriptActual = $null
    if ($PSCommandPath) {
        $oScriptActual = [System.IO.Path]::GetFullPath($PSCommandPath)
    }

    $oRetrasar = New-Object System.Collections.Generic.List[string]

    foreach ($oRuta in @($oBatRaiz, $oPs1Raiz)) {
        if (-not (Test-Path -LiteralPath $oRuta)) { continue }
        $oEsScriptEnEjecucion = ($oScriptActual -and $oRuta -eq $oScriptActual)
        if ($oEsScriptEnEjecucion) {
            $oRetrasar.Add($oRuta)
            continue
        }
        try {
            Remove-Item -LiteralPath $oRuta -Force -ErrorAction Stop
        } catch {
            $oRetrasar.Add($oRuta)
        }
    }

    if ($oRetrasar.Count -eq 0) { return }

    $oPartes = foreach ($p in $oRetrasar) {
        'del /f /q "' + $p.Replace('"', '""') + '"'
    }
    $oCmd = "ping 127.0.0.1 -n 3 >nul & " + ($oPartes -join " & ")
    Start-Process -FilePath "cmd.exe" -ArgumentList @("/c", $oCmd) -WindowStyle Hidden -ErrorAction SilentlyContinue | Out-Null
}

function Sincronizar-ProyectoEnCarpeta {
    param(
        [string]$GitExe,
        [string]$Carpeta,
        [string]$RepoUrl,
        [string]$Branch
    )

    $oEsActualizacion = Test-Path -LiteralPath (Join-Path $Carpeta ".git")
    $oRespaldos = Respaldar-ArchivosCliente -Carpeta $Carpeta -EsActualizacion:$oEsActualizacion
    try {
        if ($oEsActualizacion) {
            Write-Host "Repositorio local detectado: actualizando con git fetch..."
            Push-Location -LiteralPath $Carpeta
            try {
                & $GitExe remote get-url origin 2>$null | Out-Null
                if ($LASTEXITCODE -ne 0) {
                    & $GitExe remote add origin $RepoUrl
                } else {
                    & $GitExe remote set-url origin $RepoUrl
                }
                & $GitExe fetch --depth 1 origin $Branch
                if ($LASTEXITCODE -ne 0) { throw "git fetch falló" }
                & $GitExe checkout -B $Branch FETCH_HEAD
                if ($LASTEXITCODE -ne 0) { throw "git checkout falló" }
                & $GitExe reset --hard $Branch
                if ($LASTEXITCODE -ne 0) { throw "git reset falló" }
            } finally {
                Pop-Location
            }
            Eliminar-ArchivosSoloDesarrollo -CarpetaRaiz $Carpeta
            return
        }

        $oTemp = Join-Path $env:TEMP ("dian-clone-" + [guid]::NewGuid().ToString("n"))
        New-Item -ItemType Directory -Force -Path $oTemp | Out-Null
        try {
            Write-Host "Clonando $RepoUrl (rama $Branch) ..."
            & $GitExe clone --depth 1 --branch $Branch $RepoUrl $oTemp
            if ($LASTEXITCODE -ne 0) {
                throw "git clone falló. Comprueba internet y que la rama '$Branch' exista."
            }
            Write-Host "Copiando archivos del proyecto en: $Carpeta"
            Get-ChildItem -LiteralPath $oTemp -Force | ForEach-Object {
                if ($_.Name -eq "Publicar-Main.bat") { return }
                $oRutaDestino = Join-Path $Carpeta $_.Name
                Copy-Item -LiteralPath $_.FullName -Destination $oRutaDestino -Recurse -Force
            }
            Eliminar-ArchivosSoloDesarrollo -CarpetaRaiz $Carpeta
        } finally {
            Remove-Item -LiteralPath $oTemp -Recurse -Force -ErrorAction SilentlyContinue
        }
    } finally {
        Restaurar-ArchivosCliente -Respaldos $oRespaldos
    }
}

if (-not $PSBoundParameters.ContainsKey("ModoConsola")) {
    $ModoConsola = $true
}

if ($ModoConsola) {
    Maximizar-VentanaConsola
}

if ($SoloGit) {
    Escribir-Titulo "Herramientas DIAN  - Git"
    Write-Host "Misma lógica que el paso Git de Install.ps1 (usado por Check.bat si hace falta)."
    Write-Host ""
    $script:oCodigoSalida = 0
    try {
        $oGit = Asegurar-GitInstalado
        Escribir-CmdRutasGit -GitExe $oGit -CarpetaPs $script:DianPs
        Write-Host "[OK]   asegurar_git.cmd actualizado." -ForegroundColor Green
    } catch {
        Write-Host "ERROR: $($_.Exception.Message)" -ForegroundColor Red
        $script:oCodigoSalida = 1
    }
    if ($ModoConsola -and -not $SinPausa) {
        Write-Host ""
        Pausa-Consola
    }
    exit $script:oCodigoSalida
}

Escribir-Titulo "Herramientas DIAN  - Instalar"
Write-Host "Carpeta de instalación: $oDestino"
Write-Host ""

Confirmar-InicioInstalacion

$script:oCodigoSalida = 0
try {
    Escribir-Titulo "1. Git (AsegurarGit incorporado)"
    $oGit = Asegurar-GitInstalado

    Escribir-Titulo "2. Descarga del proyecto (archivos en esta carpeta)"
    Sincronizar-ProyectoEnCarpeta -GitExe $oGit -Carpeta $oDestino -RepoUrl $script:RepoUrl -Branch $script:Branch

    Escribir-CmdRutasGit -GitExe $oGit -CarpetaPs $script:DianPs

    Escribir-Titulo "3. Fuentes interfaz (Font Awesome)"
    $oScriptFuentesGui = Join-Path $script:DianPs "Instalar-FuentesGui.ps1"
    if (Test-Path -LiteralPath $oScriptFuentesGui) {
        . $oScriptFuentesGui
        Instalar-FuentesInterfazGui -CarpetaRaiz $script:DianRaiz
    } else {
        Write-Host "[AVISO] Falta Instalar-FuentesGui.ps1 en el proyecto clonado." -ForegroundColor Yellow
    }

    Eliminar-InstaladorArranque -CarpetaRaiz $script:DianRaiz

    Escribir-Titulo "Listo"
    Write-Host "Archivos descargados en esta carpeta (sin Install.bat ni Install.ps1 de arranque)." -ForegroundColor Green
    Write-Host ""
    Write-Host "Siguiente paso: ejecuta Check.bat (Python, librerías y .env) y luego ConsultaTerceros.bat."
} catch {
    Write-Host ""
    Write-Host "ERROR: $($_.Exception.Message)" -ForegroundColor Red
    $script:oCodigoSalida = 1
}

if ($ModoConsola) {
    Write-Host ""
    Pausa-Consola
} elseif ($script:oCodigoSalida -ne 0) {
    Escribir-Aviso "La instalación no se completó. Revise los mensajes en la ventana de PowerShell."
} elseif (-not $SinConfirmacion) {
    Escribir-Aviso "Instalación del código completada.`n`nSiguiente paso: ejecute Check.bat y luego ConsultaTerceros.bat."
}
exit $script:oCodigoSalida
