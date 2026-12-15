# Comprueba Git; si falta, descarga e instala (UAC). Descargas: UtilidadesNativas (certutil + WebClient, Win8+).
param(
    [switch]$ModoConsola
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "_Rutas.ps1")
. (Join-Path $PSScriptRoot "UtilidadesNativas.ps1")
$oCacheDir = Join-Path $PSScriptRoot "CacheInstaladores"
$oVersionGit = "2.47.1.2"
$oTagGit = "v2.47.1.windows.2"
$oNombreInstalador = "Git-$oVersionGit-64-bit.exe"
$oUrlInstalador = "https://github.com/git-for-windows/git/releases/download/$oTagGit/$oNombreInstalador"
$oInstaladorCache = Join-Path $oCacheDir $oNombreInstalador
$oCmdSalida = Join-Path $PSScriptRoot "asegurar_git.cmd"

function Escribir-Aviso {
    param([string]$Texto)
    if ($ModoConsola) {
        Write-Host $Texto
    } else {
        Add-Type -AssemblyName System.Windows.Forms | Out-Null
        [System.Windows.Forms.MessageBox]::Show(
            $Texto,
            "Herramientas DIAN — Git",
            [System.Windows.Forms.MessageBoxButtons]::OK,
            [System.Windows.Forms.MessageBoxIcon]::Information
        ) | Out-Null
    }
}

function Preguntar-SiNo {
    param([string]$Texto)
    if ($ModoConsola) {
        $oR = Read-Host "$Texto (s/n)"
        return $oR -match '^[sSyY]'
    }
    Add-Type -AssemblyName System.Windows.Forms | Out-Null
    $oRes = [System.Windows.Forms.MessageBox]::Show(
        $Texto,
        "Herramientas DIAN — Git",
        [System.Windows.Forms.MessageBoxButtons]::YesNo,
        [System.Windows.Forms.MessageBoxIcon]::Question
    )
    return $oRes -eq [System.Windows.Forms.DialogResult]::Yes
}

function Actualizar-PathSesion {
    $oMachine = [System.Environment]::GetEnvironmentVariable("Path", "Machine")
    $oUser = [System.Environment]::GetEnvironmentVariable("Path", "User")
    if ($oMachine -and $oUser) {
        $env:Path = "$oMachine;$oUser"
    } elseif ($oMachine) {
        $env:Path = $oMachine
    } elseif ($oUser) {
        $env:Path = $oUser
    }
}

function Leer-GitDesdeCmd {
    if (-not (Test-Path -LiteralPath $oCmdSalida)) { return $null }
    foreach ($oLinea in Get-Content -LiteralPath $oCmdSalida -ErrorAction SilentlyContinue) {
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
        if ($oRuta -and (Test-Path -LiteralPath $oRuta)) {
            $oCandidatos.Add($oRuta)
        }
    }

    foreach ($oExe in $oCandidatos) {
        try {
            $oSalida = & $oExe --version 2>&1
            if ($oSalida -match "git version") {
                return $oExe
            }
        } catch { }
    }
    return $null
}

function Esperar-GitDisponible {
    for ($oIntento = 1; $oIntento -le 12; $oIntento++) {
        Actualizar-PathSesion
        $oExe = Buscar-Git
        if ($oExe) { return $oExe }
        if ($ModoConsola) {
            Write-Host "Esperando a que Git quede disponible ($oIntento/12)..."
        }
        Start-Sleep -Seconds 2
    }
    return $null
}

function Obtener-InstaladorGitEnDisco {
    if ((Test-Path -LiteralPath $oInstaladorCache) -and ((Get-Item -LiteralPath $oInstaladorCache).Length -gt 5MB)) {
        return $oInstaladorCache
    }
    New-Item -ItemType Directory -Force -Path $oCacheDir | Out-Null
    if ($ModoConsola) {
        Write-Host "Descargando Git for Windows $oVersionGit ..."
        Write-Host "  -> $oInstaladorCache"
    }
    try {
        Descargar-ArchivoHttp -Url $oUrlInstalador -Destino $oInstaladorCache
    } catch {
        Escribir-Aviso "No se pudo descargar Git:`n$($_.Exception.Message)"
        exit 1
    }
    return $oInstaladorCache
}

function Ejecutar-InstaladorGit {
    param([string]$RutaInstalador)
    if ($ModoConsola) {
        Write-Host "Windows pedirá permiso (UAC) para instalar Git..."
    }
    $oArgs = @(
        "/VERYSILENT",
        "/NORESTART",
        "/NOCANCEL",
        "/SP-",
        "/CLOSEAPPLICATIONS",
        "/RESTARTWINDOWS=0",
        "/SUPPRESSMSGBOXES"
    )
    $oProc = Start-Process -FilePath $RutaInstalador -ArgumentList $oArgs -Wait -PassThru -Verb RunAs
    if ($oProc.ExitCode -ne 0) {
        Escribir-Aviso "La instalación de Git no se completó (código $($oProc.ExitCode))."
        exit 1
    }
}

function Instalar-GitConPermiso {
    $oMensaje = @(
        "No se encontró Git en este equipo."
        ""
        "Git permite sincronizar nuevas versiones del programa desde GitHub."
        ""
        "¿Desea descargarlo e instalarlo ahora?"
        "Windows pedirá permiso de administrador (UAC)."
    ) -join "`n"
    if (-not (Preguntar-SiNo $oMensaje)) {
        Escribir-Aviso "Sin Git no podrás sincronizar actualizaciones desde GitHub con git en terminal."
        exit 1
    }
    $oInstalador = Obtener-InstaladorGitEnDisco
    Ejecutar-InstaladorGit -RutaInstalador $oInstalador
}

function Escribir-CmdRutasGit {
    param([string]$GitExe)
    $oGit = $GitExe -replace '"', '""'
    @"
@echo off
set "DIAN_GIT=$oGit"
"@ | Set-Content -LiteralPath $oCmdSalida -Encoding ASCII
}

if ($ModoConsola) {
    Write-Host "Comprobando si Git está instalado..."
}
Actualizar-PathSesion

$oGit = Buscar-Git
if ($oGit -and $ModoConsola) {
    $oVer = & $oGit --version 2>$null
    Write-Host "Git detectado: $oGit"
    if ($oVer) { Write-Host "       $oVer" }
}

if (-not $oGit) {
    if ($ModoConsola) {
        Write-Host "Git no encontrado. Se ofrecerá descarga e instalación."
    }
    Instalar-GitConPermiso
    $oGit = Esperar-GitDisponible
}

if (-not $oGit) {
    Escribir-Aviso "Git sigue sin estar disponible. Cierra la ventana, abre una terminal nueva y vuelve a ejecutar Check.bat."
    exit 1
}

Escribir-CmdRutasGit -GitExe $oGit
exit 0