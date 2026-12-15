# Comprobación: estructura, .env, Python, pip, Git y caché offline (Win8+: PS System32, certutil, WebClient).
param(
    [switch]$ModoConsola
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "_Rutas.ps1")
. (Join-Path $PSScriptRoot "UtilidadesNativas.ps1")
$oRaiz = $script:DianRaiz
$oApp = $script:DianApp
$oVbs = $script:DianVbs
$oRequirements = Join-Path $oRaiz "requirements.txt"
$oEnv = Join-Path $oRaiz ".env"
$oEnvEjemplo = Join-Path $oRaiz ".env.example"
$oCmdEntorno = Join-Path $PSScriptRoot "asegurar_entorno.cmd"
$oCacheRaiz = Join-Path $PSScriptRoot "CacheInstaladores"
$oCacheRuedas = Join-Path $oCacheRaiz "wheels"
$oVersionPython = "3.13.11"
$oUrlInstaladorPython = "https://www.python.org/ftp/python/$oVersionPython/python-$oVersionPython-amd64.exe"
$oInstaladorCache = Join-Path $oCacheRaiz "python-$oVersionPython-amd64.exe"
$oVersionGit = "2.47.1.2"
$oTagGit = "v2.47.1.windows.2"
$oInstaladorGitCache = Join-Path $oCacheRaiz "Git-$oVersionGit-64-bit.exe"
$oUrlInstaladorGit = "https://github.com/git-for-windows/git/releases/download/$oTagGit/Git-$oVersionGit-64-bit.exe"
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

function Invoke-PythonSinRuido {
    param(
        [string]$PythonExe,
        [Parameter(ValueFromRemainingArguments = $true)]
        [string[]]$Argumentos
    )
    $oPrev = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        & $PythonExe @Argumentos 2>&1 | Out-Host
        return (Obtener-CodigoSalidaNativo)
    } finally {
        $ErrorActionPreference = $oPrev
    }
}

function Probar-ImportPython {
    param([string]$PythonExe, [string]$Codigo)
    & $PythonExe -c $Codigo 2>$null
    return ((Obtener-CodigoSalidaNativo) -eq 0)
}

Escribir-Titulo "Herramientas DIAN — comprobación e instalación"
Write-Host "Carpeta del proyecto: $oRaiz"

Escribir-Titulo "1. Archivos del proyecto"
$oArchivosClave = @(
    (Join-Path $oRaiz "ConsultaTerceros.bat"),
    (Join-Path $oRaiz "Check.bat"),
    (Join-Path $oRaiz "Install.bat"),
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

Escribir-Titulo "2. Python (obligatorio)"
Write-Host "Si no hay Python 3.10+, se descargará el instalador y Windows pedirá permiso (UAC) para instalarlo."
Write-Host ""

Escribir-Titulo "2b. Librerías pip (requests, pywin32, tkinter)"
$oScriptAsegurar = Join-Path $PSScriptRoot "AsegurarEntorno.ps1"
if (-not (Test-Path -LiteralPath $oScriptAsegurar)) {
    Reportar-Estado "AsegurarEntorno.ps1" $false
} else {
    $oCod = Invocar-ScriptPowerShellHijo -RutaScript $oScriptAsegurar -ArgumentosExtra @("-ModoConsola")
    if ($oCod -ne 0) {
        Reportar-Estado "Instalación de entorno" $false "Revise mensajes arriba (Python / pip)."
    } else {
        Reportar-Estado "Instalación de entorno" $true
    }
}

$oPython = Leer-PythonDesdeCmd
if (-not $oPython) {
    Reportar-Estado "Python configurado (asegurar_entorno.cmd)" $false "Cierra la ventana, abre una terminal nueva y vuelve a ejecutar Check.bat."
} else {
    Reportar-Estado "Python" $true $oPython
    $oVer = & $oPython -c "import sys; print(sys.version.split()[0])" 2>$null
    if ($oVer) { Write-Host "       Versión: $oVer" }

    Reportar-Estado "requests" (Probar-ImportPython $oPython "import requests")
    Reportar-Estado "pywin32 / win32com" (Probar-ImportPython $oPython "import win32com.client")
    Reportar-Estado "tkinter (menú gráfico)" (Probar-ImportPython $oPython "import tkinter")
}

Escribir-Titulo "2c. Git (actualizaciones desde GitHub)"
Write-Host "Si no hay Git, se descargará Git for Windows e instalará con permiso (UAC)."
Write-Host ""
$oScriptGit = Join-Path $PSScriptRoot "AsegurarGit.ps1"
if (-not (Test-Path -LiteralPath $oScriptGit)) {
    Reportar-Estado "AsegurarGit.ps1" $false
} else {
    $oCodGit = Invocar-ScriptPowerShellHijo -RutaScript $oScriptGit -ArgumentosExtra @("-ModoConsola")
    if ($oCodGit -ne 0) {
        Reportar-Estado "Instalación de Git" $false "Necesario para clonar/actualizar desde GitHub."
    } else {
        Reportar-Estado "Instalación de Git" $true
    }
}
if (Test-Path -LiteralPath $oCmdGit) {
    foreach ($oLinea in Get-Content -LiteralPath $oCmdGit -ErrorAction SilentlyContinue) {
        if ($oLinea -match '^\s*set\s+"DIAN_GIT=(.+)"\s*$') {
            $oGitExe = $Matches[1].Trim()
            if (Test-Path -LiteralPath $oGitExe) {
                $oGitVer = & $oGitExe --version 2>$null
                Reportar-Estado "Git en PATH" $true "$oGitVer ($oGitExe)"
            }
            break
        }
    }
} else {
    $oGitCmd = Get-Command git -ErrorAction SilentlyContinue
    if ($oGitCmd) {
        Reportar-Estado "Git en PATH" $true (& git --version 2>$null)
    } else {
        Reportar-Estado "Git en PATH" $false "Ejecuta de nuevo Check.bat tras instalar."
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
  $oCodigoSync = @"
import importlib.util
spec = importlib.util.spec_from_file_location('dian_ct', r'$(Join-Path $oApp 'ConsultaTerceros.py')')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
print(mod.oDirectorioApp)
"@
    try {
        $oAppRuta = & $oPython -c $oCodigoSync 2>$null
        if ((Obtener-CodigoSalidaNativo) -eq 0 -and $oAppRuta) {
            Reportar-Estado "DIAN_CARPETA_APP" $true $oAppRuta.Trim()
        } else {
            Reportar-Estado "DIAN_CARPETA_APP" $false "No se pudo alinear .env con la carpeta App."
        }
    } catch {
        Reportar-Estado "DIAN_CARPETA_APP" $false $_.Exception.Message
    }
}

Escribir-Titulo "5. Descargas para equipos nuevos (caché local)"
New-Item -ItemType Directory -Force -Path $oCacheRuedas | Out-Null

if ($oPython -and (Test-Path -LiteralPath $oRequirements)) {
    Write-Host "Guardando wheels de pip en: $oCacheRuedas"
  [void](Invoke-PythonSinRuido -PythonExe $oPython -m pip download -r $oRequirements -d $oCacheRuedas)
    $oCantRuedas = (Get-ChildItem -LiteralPath $oCacheRuedas -File -ErrorAction SilentlyContinue | Measure-Object).Count
    Reportar-Estado "Caché pip (wheels)" ($oCantRuedas -gt 0) "$oCantRuedas archivo(s). Instalar sin internet: pip install --no-index --find-links=`"$oCacheRuedas`" -r requirements.txt"
} else {
    Reportar-Estado "Caché pip (wheels)" $false "Sin Python o sin requirements.txt." -SoloAviso
}

try {
    if (-not (Test-Path -LiteralPath $oInstaladorCache)) {
        Write-Host "Descargando instalador de Python $oVersionPython ..."
        Descargar-ArchivoHttp -Url $oUrlInstaladorPython -Destino $oInstaladorCache
    }
    $oTam = (Get-Item -LiteralPath $oInstaladorCache).Length
    Reportar-Estado "Instalador Python en caché" ($oTam -gt 1MB) $oInstaladorCache
} catch {
    Reportar-Estado "Instalador Python en caché" $false $_.Exception.Message -SoloAviso
}

try {
    if (-not (Test-Path -LiteralPath $oInstaladorGitCache)) {
        Write-Host "Descargando instalador de Git $oVersionGit ..."
        Descargar-ArchivoHttp -Url $oUrlInstaladorGit -Destino $oInstaladorGitCache
    }
    $oTamGit = (Get-Item -LiteralPath $oInstaladorGitCache).Length
    Reportar-Estado "Instalador Git en caché" ($oTamGit -gt 5MB) $oInstaladorGitCache
} catch {
    Reportar-Estado "Instalador Git en caché" $false $_.Exception.Message -SoloAviso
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