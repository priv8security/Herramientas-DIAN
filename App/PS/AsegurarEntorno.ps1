# Comprueba Python, lo instala si falta (UAC). Descargas: UtilidadesNativas (certutil + WebClient, Win8+).
param(
    [switch]$ModoConsola
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "_Rutas.ps1")
. (Join-Path $PSScriptRoot "_ConfigEntorno.ps1")
. (Join-Path $PSScriptRoot "UtilidadesNativas.ps1")
if ($ModoConsola) {
    Maximizar-VentanaConsola
}
$oRaiz = $script:DianRaiz
$oRequirements = Join-Path $oRaiz "requirements.txt"
# asegurar_entorno.cmd: solo en disco local (DIAN_PY/DIAN_PYW); no se versiona en git.
$oCmdSalida = Join-Path $PSScriptRoot "asegurar_entorno.cmd"
$oVersionPython = $script:DianVersionPython
$oUrlInstalador = $script:DianUrlInstaladorPython
$oNombreInstalador = $script:DianNombreInstaladorPython

function Escribir-Aviso {
    param([string]$Texto)
    if ($ModoConsola) {
        Write-Host $Texto
    } else {
        Add-Type -AssemblyName System.Windows.Forms | Out-Null
        [System.Windows.Forms.MessageBox]::Show(
            $Texto,
            "Herramientas DIAN",
            [System.Windows.Forms.MessageBoxButtons]::OK,
            [System.Windows.Forms.MessageBoxIcon]::Information
        ) | Out-Null
    }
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
        "Herramientas DIAN",
        [System.Windows.Forms.MessageBoxButtons]::YesNo,
        [System.Windows.Forms.MessageBoxIcon]::Question
    )
    return $oRes -eq [System.Windows.Forms.DialogResult]::Yes
}

function Buscar-InterpretePython {
    $oCandidatos = New-Object System.Collections.Generic.List[string]

    $oPyLauncher = Get-Command py -ErrorAction SilentlyContinue
    if ($oPyLauncher) {
        try {
            $oRuta = & py -3 -c "import sys; print(sys.executable)" 2>$null
            if ($oRuta -and (Test-Path -LiteralPath $oRuta.Trim())) {
                $oCandidatos.Add($oRuta.Trim())
            }
        } catch { }
    }

    foreach ($oNombre in @("python", "python3")) {
        $oCmd = Get-Command $oNombre -ErrorAction SilentlyContinue
        if ($oCmd -and $oCmd.Source -and (Test-Path -LiteralPath $oCmd.Source)) {
            $oCandidatos.Add($oCmd.Source)
        }
    }

    $oBaseLocal = Join-Path $env:LOCALAPPDATA "Programs\Python"
    if (Test-Path -LiteralPath $oBaseLocal) {
        Get-ChildItem -LiteralPath $oBaseLocal -Directory -ErrorAction SilentlyContinue | ForEach-Object {
            $oExe = Join-Path $_.FullName "python.exe"
            if (Test-Path -LiteralPath $oExe) {
                $oCandidatos.Add($oExe)
            }
        }
    }

    $oBaseCore = Join-Path $env:LOCALAPPDATA "Python"
    if (Test-Path -LiteralPath $oBaseCore) {
        Get-ChildItem -LiteralPath $oBaseCore -Directory -ErrorAction SilentlyContinue | ForEach-Object {
            $oExe = Join-Path $_.FullName "python.exe"
            if (Test-Path -LiteralPath $oExe) {
                $oCandidatos.Add($oExe)
            }
        }
    }

    foreach ($oExe in $oCandidatos) {
        try {
            $oNull = & $oExe -c "import sys; assert sys.version_info >= (3, 10)" 2>$null
            if ($LASTEXITCODE -ne 0) { continue }
            return $oExe
        } catch { }
    }
    return $null
}

function Resolver-Pythonw {
    param([string]$PythonExe)
    $oDir = Split-Path -Parent $PythonExe
    $oW = Join-Path $oDir "pythonw.exe"
    if (Test-Path -LiteralPath $oW) {
        return $oW
    }
    return $PythonExe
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

function Esperar-PythonDisponible {
    for ($oIntento = 1; $oIntento -le 15; $oIntento++) {
        Actualizar-PathSesion
        $oExe = Buscar-InterpretePython
        if ($oExe) { return $oExe }
        if ($ModoConsola) {
            Write-Host "Esperando a que Python quede disponible ($oIntento/15)..."
        }
        Start-Sleep -Seconds 2
    }
    return $null
}

function Ejecutar-InstaladorPython {
    param([string]$RutaInstalador)

    $oArgs = @(
        "/passive",
        "InstallAllUsers=0",
        "PrependPath=1",
        "Include_pip=1",
        "Include_launcher=1"
    )
    if ($ModoConsola) {
        Write-Host "Windows pedirá permiso (UAC) para instalar Python..."
    }
    try {
        $oProc = Start-Process -FilePath $RutaInstalador -ArgumentList $oArgs -Wait -PassThru -Verb RunAs
        if ($oProc.ExitCode -ne 0 -and $oProc.ExitCode -ne 3010) {
            Escribir-Aviso "La instalación de Python no se completó (código $($oProc.ExitCode))."
            exit 1
        }
    } finally {
        if ($RutaInstalador -like "$($env:TEMP)*") {
            Remove-Item -LiteralPath $RutaInstalador -Force -ErrorAction SilentlyContinue
        }
    }
}

function Obtener-InstaladorPythonEnDisco {
    $oTmp = Join-Path $env:TEMP ("HerramientasDIAN-" + $oNombreInstalador)
    if (Test-Path -LiteralPath $oTmp) {
        Remove-Item -LiteralPath $oTmp -Force -ErrorAction SilentlyContinue
    }
    if ($ModoConsola) {
        Write-Host "Descargando Python $oVersionPython desde python.org (instalación en este equipo)..."
        Write-Host "  -> $oTmp"
    }

    try {
        Descargar-ArchivoHttp -Url $oUrlInstalador -Destino $oTmp
    } catch {
        Escribir-Aviso "No se pudo descargar Python:`n$($_.Exception.Message)`n`nComprueba la conexión o ejecuta Check.bat cuando tengas internet."
        exit 1
    }
    return $oTmp
}

function Instalar-PythonConPermiso {
    $oMensajePermiso = @(
        "No se encontró Python 3.10 o superior en este equipo."
        ""
        "¿Desea descargarlo e instalarlo ahora?"
        "Windows pedirá permiso de administrador (UAC) para completar la instalación."
    ) -join "`n"

    if (-not (Preguntar-SiNo $oMensajePermiso)) {
        Escribir-Aviso "Sin Python no se puede ejecutar Herramientas DIAN.`n`nInstálalo desde https://www.python.org/downloads/ marcando «Add python.exe to PATH»."
        exit 1
    }

    Actualizar-PathSesion
    $oYa = Buscar-InterpretePython
    if ($oYa) { return }

    $oInstalador = Obtener-InstaladorPythonEnDisco
    Ejecutar-InstaladorPython -RutaInstalador $oInstalador
}

function Invoke-PythonSinRuido {
    param(
        [string]$PythonExe,
        [string[]]$Argumentos
    )
    $oPrev = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        & $PythonExe @Argumentos 2>&1 | Out-Null
        if ($PSVersionTable.PSVersion.Major -ge 4) {
            return $LASTEXITCODE
        }
        return $(if ($?) { 0 } else { 1 })
    } finally {
        $ErrorActionPreference = $oPrev
    }
}

function Probar-ModulosPythonRequeridos {
    param([string]$PythonExe)
    return ((Invoke-PythonSinRuido -PythonExe $PythonExe -Argumentos @(
            "-c", "import requests; import win32com.client; import tkinter"
        )) -eq 0)
}

function Ejecutar-Pywin32Postinstall {
    param([string]$PythonExe)

    $oPost = & $PythonExe -c "import importlib.util; print(importlib.util.find_spec('pywin32_postinstall') is not None)" 2>$null
    if ($oPost -ne "True") { return }

    if ((Invoke-PythonSinRuido -PythonExe $PythonExe -Argumentos @("-m", "pywin32_postinstall", "-install")) -eq 0) {
        return
    }
    if ((Invoke-PythonSinRuido -PythonExe $PythonExe -Argumentos @("-c", "import win32com.client")) -eq 0) {
        if ($ModoConsola) {
            Write-Host "[AVISO] pywin32_postinstall sin permisos elevados; win32com ya responde." -ForegroundColor Yellow
        }
        return
    }

    if ($ModoConsola) {
        Write-Host "pywin32 requiere permiso de administrador (UAC) para registrarse en Windows..."
    }
    try {
        $oProc = Start-Process -FilePath $PythonExe -ArgumentList @(
            "-m", "pywin32_postinstall", "-install"
        ) -Wait -PassThru -Verb RunAs -ErrorAction Stop
        if ($oProc.ExitCode -ne 0 -and $ModoConsola) {
            Write-Host "[AVISO] pywin32_postinstall (UAC) código $($oProc.ExitCode)." -ForegroundColor Yellow
        }
    } catch {
        if ($ModoConsola) {
            Write-Host "[AVISO] No se ejecutó pywin32_postinstall con UAC: $($_.Exception.Message)" -ForegroundColor Yellow
        }
    }
}

function Instalar-DependenciasPip {
    param([string]$PythonExe)

    if (-not (Test-Path -LiteralPath $oRequirements)) {
        return
    }

    if (Probar-ModulosPythonRequeridos -PythonExe $PythonExe) {
        if ($ModoConsola) {
            Write-Host "Librerías pip ya disponibles (requests, pywin32, tkinter)."
        }
        return
    }

    if ($ModoConsola) {
        Write-Host "Comprobando librerías (pip)..."
    }

    [void](Invoke-PythonSinRuido -PythonExe $PythonExe -Argumentos @("-m", "pip", "install", "--upgrade", "pip"))
    $oCodPip = Invoke-PythonSinRuido -PythonExe $PythonExe -Argumentos @("-m", "pip", "install", "-r", $oRequirements)
    if ($oCodPip -ne 0) {
        $oCodPip = Invoke-PythonSinRuido -PythonExe $PythonExe -Argumentos @("-m", "pip", "install", "--user", "-r", $oRequirements)
    }
    if ($oCodPip -ne 0 -and -not (Probar-ModulosPythonRequeridos -PythonExe $PythonExe)) {
        Escribir-Aviso "No se pudieron instalar todas las dependencias.`nRevise su conexión, acepte UAC si se pide, e intente:`n`"$PythonExe`" -m pip install -r `"$oRequirements`""
        exit 1
    } elseif ($oCodPip -ne 0 -and $ModoConsola) {
        Write-Host "[AVISO] pip reportó error pero los módulos necesarios ya están instalados." -ForegroundColor Yellow
    }

    Ejecutar-Pywin32Postinstall -PythonExe $PythonExe

    if (-not (Probar-ModulosPythonRequeridos -PythonExe $PythonExe)) {
        Escribir-Aviso "Faltan módulos (requests, pywin32 o tkinter). Ejecute Check.bat de nuevo y acepte UAC si Windows lo pide."
        exit 1
    }
}

function Escribir-CmdRutas {
    param([string]$PythonExe, [string]$PythonwExe)
    $oPy = $PythonExe -replace '"', '""'
    $oPyw = $PythonwExe -replace '"', '""'
    @"
@echo off
set "DIAN_PY=$oPy"
set "DIAN_PYW=$oPyw"
"@ | Set-Content -LiteralPath $oCmdSalida -Encoding ASCII
}

if ($ModoConsola) {
    Write-Host "Comprobando si Python 3.10 o superior está instalado..."
}
Actualizar-PathSesion

$oPython = Buscar-InterpretePython
if ($oPython -and $ModoConsola) {
    $oVer = & $oPython -c "import sys; print(sys.version.split()[0])" 2>$null
    Write-Host "Python detectado: $oPython"
    if ($oVer) { Write-Host "Versión: $oVer" }
}

if (-not $oPython) {
    if ($ModoConsola) {
        Write-Host "Python no encontrado. Se ofrecerá descarga e instalación."
    }
    Instalar-PythonConPermiso
    $oPython = Esperar-PythonDisponible
}

if (-not $oPython) {
    Escribir-Aviso "Python sigue sin estar disponible tras instalar.`n`nCierra esta ventana, abre una terminal nueva y vuelve a ejecutar Check.bat o ConsultaTerceros.bat."
    exit 1
}

$oPythonw = Resolver-Pythonw -PythonExe $oPython
Escribir-CmdRutas -PythonExe $oPython -PythonwExe $oPythonw
Instalar-DependenciasPip -PythonExe $oPython

$oScriptFuentesGui = Join-Path $script:DianPs "Instalar-FuentesGui.ps1"
if (Test-Path -LiteralPath $oScriptFuentesGui) {
    if ($ModoConsola) {
        Write-Host ""
        Write-Host "Comprobando fuentes Font Awesome (iconos de la ventana)..."
    }
    . $oScriptFuentesGui
    try {
        Instalar-FuentesInterfazGui -CarpetaRaiz $script:DianRaiz
    } catch {
        if ($ModoConsola) {
            Write-Host "AVISO: fuentes de interfaz: $($_.Exception.Message)" -ForegroundColor Yellow
        }
    }
}
exit 0
