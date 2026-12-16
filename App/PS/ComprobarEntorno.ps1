# Comprobación: estructura, .env, Python, pip, Git y caché offline (Win8+: PS System32, certutil, WebClient).
param(
    [switch]$ModoConsola
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "_Rutas.ps1")
. (Join-Path $PSScriptRoot "_ConfigEntorno.ps1")
. (Join-Path $PSScriptRoot "UtilidadesNativas.ps1")
Maximizar-VentanaConsola
$oRaiz = $script:DianRaiz
$oApp = $script:DianApp
$oVbs = $script:DianVbs
$oRequirements = Join-Path $oRaiz "requirements.txt"
$oEnv = Join-Path $oRaiz ".env"
$oEnvEjemplo = Join-Path $oRaiz ".env.example"
$oCmdEntorno = Join-Path $PSScriptRoot "asegurar_entorno.cmd"
$oCacheRaiz = Join-Path $PSScriptRoot "CacheInstaladores"
$oCacheRuedas = Join-Path $oCacheRaiz "wheels"
$oVersionGit = $script:DianVersionGit
$oTagGit = $script:DianTagGit
$oInstaladorGitCache = Join-Path $oCacheRaiz $script:DianNombreInstaladorGit
$oUrlInstaladorGit = $script:DianUrlInstaladorGit
$oCmdGit = Join-Path $PSScriptRoot "asegurar_git.cmd"

$script:oFallos = 0
$script:oAvisos = 0

function Escribir-Titulo {
    param([string]$Texto)
    Write-Host ""
    Write-Host "=== $Texto ===" -ForegroundColor Cyan
}

function Reportar-Estado {
    param(
        [string]$Nombre,
        [bool]$Ok,
        [string]$Detalle = "",
        [switch]$SoloAviso
    )
    if ($Ok) {
        Write-Host "[OK]   $Nombre" -ForegroundColor Green
        if ($Detalle) { Write-Host "       $Detalle" }
    } elseif ($SoloAviso) {
        $script:oAvisos++
        Write-Host "[AVISO] $Nombre" -ForegroundColor Yellow
        if ($Detalle) { Write-Host "        $Detalle" }
    } else {
        $script:oFallos++
        Write-Host "[FALTA] $Nombre" -ForegroundColor Red
        if ($Detalle) { Write-Host "        $Detalle" }
    }
}

function Leer-PythonDesdeCmd {
    if (-not (Test-Path -LiteralPath $oCmdEntorno)) { return $null }
    foreach ($oLinea in Get-Content -LiteralPath $oCmdEntorno -ErrorAction SilentlyContinue) {
        if ($oLinea -match '^\s*set\s+"DIAN_PY=(.+)"\s*$') {
            $oExe = $Matches[1].Trim()
            if ($oExe -and (Test-Path -LiteralPath $oExe)) { return $oExe }
        }
    }
    return $null
}

function Invoke-PythonLinea {
    param(
        [string]$PythonExe,
        [string[]]$Argumentos,
        [switch]$Silencioso
    )
    $oPrev = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        if ($Silencioso) {
            & $PythonExe @Argumentos 2>&1 | Out-Null
        } else {
            & $PythonExe @Argumentos 2>&1 | ForEach-Object {
                if ($_ -is [System.Management.Automation.ErrorRecord]) {
                    Write-Host $_.Exception.Message
                } else {
                    Write-Host $_
                }
            }
        }
        return (Obtener-CodigoSalidaNativo)
    } finally {
        $ErrorActionPreference = $oPrev
    }
}

function Leer-GitDesdeCmd {
    if (-not (Test-Path -LiteralPath $oCmdGit)) { return $null }
    foreach ($oLinea in Get-Content -LiteralPath $oCmdGit -ErrorAction SilentlyContinue) {
        if ($oLinea -match '^\s*set\s+"DIAN_GIT=(.+)"\s*$') {
            $oExe = $Matches[1].Trim()
            if ($oExe -and (Test-Path -LiteralPath $oExe)) { return $oExe }
        }
    }
    return $null
}

function Buscar-GitEnSistema {
    $oDesdeCmd = Leer-GitDesdeCmd
    if ($oDesdeCmd) { return $oDesdeCmd }
    foreach ($oRuta in @(
            "${env:ProgramFiles}\Git\cmd\git.exe",
            "${env:ProgramFiles(x86)}\Git\cmd\git.exe"
        )) {
        if ($oRuta -and (Test-Path -LiteralPath $oRuta)) { return $oRuta }
    }
    $oCmd = Get-Command git -ErrorAction SilentlyContinue
    if ($oCmd -and $oCmd.Source -and (Test-Path -LiteralPath $oCmd.Source)) {
        return $oCmd.Source
    }
    return $null
}

function Actualizar-PathSesion {
    $oMachine = [System.Environment]::GetEnvironmentVariable("Path", "Machine")
    $oUser = [System.Environment]::GetEnvironmentVariable("Path", "User")
    if ($oMachine -and $oUser) { $env:Path = "$oMachine;$oUser" }
    elseif ($oMachine) { $env:Path = $oMachine }
    elseif ($oUser) { $env:Path = $oUser }
}

function Probar-ImportPython {
    param([string]$PythonExe, [string]$Codigo)
    & $PythonExe -c $Codigo 2>$null
    return ((Obtener-CodigoSalidaNativo) -eq 0)
}

function Buscar-InterpretePythonEnSistema {
    Actualizar-PathSesion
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
            if (Test-Path -LiteralPath $oExe) { $oCandidatos.Add($oExe) }
        }
    }

    $oBaseCore = Join-Path $env:LOCALAPPDATA "Python"
    if (Test-Path -LiteralPath $oBaseCore) {
        Get-ChildItem -LiteralPath $oBaseCore -Directory -ErrorAction SilentlyContinue | ForEach-Object {
            $oExe = Join-Path $_.FullName "python.exe"
            if (Test-Path -LiteralPath $oExe) { $oCandidatos.Add($oExe) }
        }
    }

    foreach ($oExe in $oCandidatos) {
        try {
            $oNull = & $oExe -c "import sys; assert sys.version_info >= (3, 10)" 2>$null
            if ((Obtener-CodigoSalidaNativo) -ne 0) { continue }
            return $oExe
        } catch { }
    }
    return $null
}

Escribir-Titulo "Herramientas DIAN  - comprobación e instalación"
if (Test-SesionAdministrador) {
    Write-Host "Sesión con permisos de administrador (UAC)." -ForegroundColor Green
} else {
    Write-Host "[AVISO] Sin permisos de administrador: ejecute Check.bat y acepte UAC al inicio." -ForegroundColor Yellow
}
Write-Host "Carpeta del proyecto: $oRaiz"

Escribir-Titulo "1. Archivos del proyecto"
$oArchivosClave = @(
    (Join-Path $oRaiz "ConsultaTerceros.bat"),
    (Join-Path $oRaiz "Check.bat"),
    (Join-Path $oRaiz "requirements.txt"),
    (Join-Path $oApp "ConsultaTerceros.py"),
    (Join-Path $oVbs "consultar_tercero.bas"),
    (Join-Path $oVbs "ConsultaTerceros_inicio.vbs"),
    (Join-Path $PSScriptRoot "AsegurarEntorno.ps1"),
    (Join-Path $oRaiz "ReemplazarCaracteresEspeciales.txt"),
    (Join-Path $oRaiz "CheckForUpdates.txt")
)
foreach ($oRuta in $oArchivosClave) {
    $oNombre = Split-Path -Leaf $oRuta
    Reportar-Estado $oNombre (Test-Path -LiteralPath $oRuta)
}
$oRutaInstallBat = Join-Path $oRaiz "Install.bat"
if (Test-Path -LiteralPath $oRutaInstallBat) {
    Write-Host "[OK]   Install.bat (solo instalador inicial; no obligatorio después)" -ForegroundColor Green
} else {
    Write-Host "[INFO] Install.bat ausente  - normal: se usa una vez para clonar y luego se elimina." -ForegroundColor DarkGray
}

Escribir-Titulo "2. Python y librerías pip (obligatorio)"
Write-Host "Durante este paso Windows puede pedir permiso (UAC) para:"
Write-Host "  · instalar Python si no está en el equipo;"
Write-Host "  · registrar pywin32 (win32com / Excel)."
Write-Host "Acepte UAC cuando aparezca para completar Check.bat."
Write-Host ""

$oCodAsegurar = 0
$oScriptAsegurar = Join-Path $PSScriptRoot "AsegurarEntorno.ps1"
if (-not (Test-Path -LiteralPath $oScriptAsegurar)) {
    Reportar-Estado "AsegurarEntorno.ps1" $false
} else {
    Write-Host "Ejecutando AsegurarEntorno.ps1 ..."
    $oCodAsegurar = Invocar-ScriptPowerShellHijo -RutaScript $oScriptAsegurar -ArgumentosExtra @("-ModoConsola")
    Write-Host ""
}

$script:oEntornoPythonOk = $false
$oPython = Leer-PythonDesdeCmd
if (-not $oPython) {
    $oPython = Buscar-InterpretePythonEnSistema
}
if (-not $oPython) {
    Reportar-Estado "Python configurado (asegurar_entorno.cmd)" $false "Cierra la ventana, abre una terminal nueva y vuelve a ejecutar Check.bat."
} else {
    Reportar-Estado "Python" $true $oPython
    $oVer = & $oPython -c "import sys; print(sys.version.split()[0])" 2>$null
    if ($oVer) { Write-Host "       Versión: $oVer" }

    $oOkReq = Probar-ImportPython $oPython "import requests"
    $oOkWin = Probar-ImportPython $oPython "import win32com.client"
    $oOkTk = Probar-ImportPython $oPython "import tkinter"
    Reportar-Estado "requests" $oOkReq
    Reportar-Estado "pywin32 / win32com" $oOkWin
    Reportar-Estado "tkinter (menú gráfico)" $oOkTk

    $script:oEntornoPythonOk = $oOkReq -and $oOkWin -and $oOkTk
    if ($script:oEntornoPythonOk) {
        Reportar-Estado "Python y librerías pip" $true "Entorno listo."
        if ($oCodAsegurar -ne 0) {
            Write-Host "       (AsegurarEntorno.ps1 avisó de permisos o pip; el entorno sigue usable.)" -ForegroundColor DarkGray
        }
    } else {
        Reportar-Estado "Python y librerías pip" $false "Revise mensajes arriba, acepte UAC si se pidió, y ejecute de nuevo Check.bat."
    }
}

Escribir-Titulo "2c. Git (actualizaciones desde GitHub)"
Write-Host "Git se instala en Install.ps1; aquí solo se verifica o completa vía Install.ps1 -SoloGit (AsegurarGit.ps1)."
Write-Host "Si falta Git, Windows puede pedir UAC (igual que en Install.bat)."
Write-Host ""
Actualizar-PathSesion
$script:oGitDetectado = $null
$oGitPrevio = Buscar-GitEnSistema
if ($oGitPrevio) {
    $script:oGitDetectado = $oGitPrevio
    $oGitVerP = & $oGitPrevio --version 2>$null
    Write-Host "Git ya detectado: $oGitPrevio"
    if ($oGitVerP) { Write-Host "       $oGitVerP" }
}
$oScriptGit = Join-Path $PSScriptRoot "AsegurarGit.ps1"
if (-not (Test-Path -LiteralPath $oScriptGit)) {
    Reportar-Estado "AsegurarGit.ps1" $false
} else {
    $oCodGit = Invocar-ScriptPowerShellHijo -RutaScript $oScriptGit -ArgumentosExtra @("-SinPausa")
    Actualizar-PathSesion
    $oGitFinal = Buscar-GitEnSistema
    if ($oGitFinal) {
        $script:oGitDetectado = $oGitFinal
        $oGitVer = & $oGitFinal --version 2>$null
        Reportar-Estado "Git" $true "$oGitVer ($oGitFinal)"
        if ($oCodGit -ne 0) {
            Write-Host "       (AsegurarGit.ps1 avisó de un detalle; Git sigue usable.)" -ForegroundColor DarkGray
        }
    } elseif ($oCodGit -ne 0) {
        Reportar-Estado "Git" $false "Instálalo o ejecuta Check.bat de nuevo tras Install.ps1."
    } else {
        Reportar-Estado "Git" $false "No se encontró git.exe tras AsegurarGit.ps1."
    }
}

Escribir-Titulo "3. Configuración (.env)"
if (-not (Test-Path -LiteralPath $oEnv)) {
    if (Test-Path -LiteralPath $oEnvEjemplo) {
        Copy-Item -LiteralPath $oEnvEjemplo -Destination $oEnv -Force
        Reportar-Estado ".env creado desde .env.example" $true "Ajusta DIAN_CARPETA_APP si moviste la carpeta."
    } else {
        Reportar-Estado ".env" $false "Copia .env.example a .env manualmente."
    }
} else {
    Reportar-Estado ".env" $true
}
Escribir-Titulo "4. Sincronizar ruta en .env"
if ($oPython -and (Test-Path -LiteralPath (Join-Path $oApp "ConsultaTerceros.py"))) {
    try {
        $oAppReal = (Get-Item -LiteralPath (Join-Path $oApp "ConsultaTerceros.py")).Directory.FullName
        $oCodigoSync = @"
import sys
from pathlib import Path
sys.path.insert(0, r'$($oApp -replace "'", "''")')
from dian.config_env import ConfigEnv
o_app = Path(r'$($oAppReal -replace "'", "''")').resolve()
ConfigEnv.actualizar_clave(Path(r'$($oRaiz -replace "'", "''")'), ConfigEnv.CLAVE_CARPETA_APP, o_app.as_posix())
print(o_app.as_posix())
"@
        $oAppRuta = & $oPython -c $oCodigoSync 2>&1
        $oCodSync = Obtener-CodigoSalidaNativo
        if ($oCodSync -eq 0 -and $oAppRuta) {
            $oLinea = ($oAppRuta | Where-Object { $_ -is [string] } | Select-Object -Last 1)
            if (-not $oLinea) { $oLinea = "$oAppRuta".Trim() }
            Reportar-Estado "DIAN_CARPETA_APP" $true $oLinea.Trim()
        } else {
            $oDetalle = ($oAppRuta | Out-String).Trim()
            if (-not $oDetalle) { $oDetalle = "No se pudo alinear .env con la carpeta App." }
            Reportar-Estado "DIAN_CARPETA_APP" $false $oDetalle
        }
    } catch {
        Reportar-Estado "DIAN_CARPETA_APP" $false $_.Exception.Message
    }
}

Escribir-Titulo "5. Caché opcional sin internet (Git / wheels pip)"
Write-Host "Python se instala en el equipo con AsegurarEntorno.ps1 (paso 2); aquí no se guarda instalador de Python."
Write-Host "Solo se descarga Git en caché si falta Git, o wheels si faltan librerías pip."
Write-Host ""

if (-not $script:oGitDetectado) {
    Actualizar-PathSesion
    $script:oGitDetectado = Buscar-GitEnSistema
}

$oQuiereCacheGit = -not $script:oGitDetectado
$oQuiereCacheWheels = $oPython -and -not $script:oEntornoPythonOk -and (Test-Path -LiteralPath $oRequirements)

if (-not $oQuiereCacheGit -and -not $oQuiereCacheWheels) {
    Write-Host "[INFO] Caché omitida: Git y librerías pip ya están en este equipo." -ForegroundColor DarkGray
} else {
    if ($oQuiereCacheWheels -or $oQuiereCacheGit) {
        New-Item -ItemType Directory -Force -Path $oCacheRaiz | Out-Null
    }
    if ($oQuiereCacheWheels) {
        New-Item -ItemType Directory -Force -Path $oCacheRuedas | Out-Null
        Write-Host "Guardando wheels en: $oCacheRuedas"
        $oCodDl = Invoke-PythonLinea -PythonExe $oPython -Argumentos @(
            "-m", "pip", "download", "-r", $oRequirements, "-d", $oCacheRuedas
        )
        $oCantRuedas = (Get-ChildItem -LiteralPath $oCacheRuedas -Filter "*.whl" -File -ErrorAction SilentlyContinue | Measure-Object).Count
        if ($oCodDl -eq 0 -and $oCantRuedas -gt 0) {
            Reportar-Estado "Caché pip (wheels)" $true "$oCantRuedas wheel(s). Offline: pip install --no-index --find-links=`"$oCacheRuedas`" -r requirements.txt"
        } else {
            Reportar-Estado "Caché pip (wheels)" $false "Opcional; falló la descarga o quedó vacía (código $oCodDl)." -SoloAviso
        }
    }

    if ($oQuiereCacheGit) {
        try {
            if (-not (Test-Path -LiteralPath $oInstaladorGitCache)) {
                Write-Host "Descargando instalador de Git $oVersionGit (no hay Git en el equipo)..."
                $oTmpGit = Join-Path $env:TEMP ("HerramientasDIAN-" + $script:DianNombreInstaladorGit)
                if (Test-Path -LiteralPath $oTmpGit) {
                    Remove-Item -LiteralPath $oTmpGit -Force -ErrorAction SilentlyContinue
                }
                Descargar-ArchivoHttp -Url $oUrlInstaladorGit -Destino $oTmpGit
                Copy-Item -LiteralPath $oTmpGit -Destination $oInstaladorGitCache -Force
                Remove-Item -LiteralPath $oTmpGit -Force -ErrorAction SilentlyContinue
            }
            if (-not (Test-Path -LiteralPath $oInstaladorGitCache)) {
                throw "No se creo el archivo en caché tras la descarga."
            }
            $oTamGit = (Get-Item -LiteralPath $oInstaladorGitCache).Length
            Reportar-Estado "Instalador Git en caché" ($oTamGit -gt 5MB) $oInstaladorGitCache
        } catch {
            Reportar-Estado "Instalador Git en caché" $false $_.Exception.Message -SoloAviso
        }
    }
}

Escribir-Titulo "Resumen"
if ($script:oFallos -eq 0) {
    Write-Host "Listo para usar. Ejecuta ConsultaTerceros.bat y (en Excel) instala la macro (opción 1)." -ForegroundColor Green
    if ($script:oAvisos -gt 0) {
        Write-Host "Hubo $script:oAvisos aviso(s); revisa arriba." -ForegroundColor Yellow
    }
    exit 0
}

Write-Host "Quedaron $script:oFallos problema(s) sin resolver. Corrige lo marcado [FALTA] y vuelve a ejecutar Check.bat." -ForegroundColor Red
exit 1
