@echo off
setlocal
cd /d "%~dp0"

:: Win8+: certutil o WebClient; PowerShell 5.1 en System32 (sin winget).
:: URL raw de Install.ps1 en GitHub (completa). Dejar vacio hasta publicar.
set "DIAN_URL_INSTALL_PS1="

set "DIAN_POWERSHELL=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if not exist "%DIAN_POWERSHELL%" set "DIAN_POWERSHELL=powershell.exe"
set "DIAN_CERTUTIL=%SystemRoot%\System32\certutil.exe"

if exist "%SystemRoot%\System32\chcp.com" (
    "%SystemRoot%\System32\chcp.com" 65001 >nul 2>&1
)

set "CARPETA_PS=%~dp0App\PS"
set "PS1=%CARPETA_PS%\Install.ps1"

echo.
echo ===============================================
echo  Herramientas DIAN - Install.bat
echo  Doble clic: descarga Install.ps1 y el proyecto.
echo ===============================================
echo.

if "%DIAN_URL_INSTALL_PS1%"=="" (
    echo [Install.bat] Falta configurar DIAN_URL_INSTALL_PS1 al inicio de este archivo.
    echo Ejemplo: https://raw.githubusercontent.com/priv8security/Herramientas-DIAN/refs/heads/main/App/PS/Install.ps1
    pause
    exit /b 1
)

if not exist "%CARPETA_PS%" mkdir "%CARPETA_PS%"

echo Descargando App\PS\Install.ps1 ...
set "OK_DL=0"
if exist "%DIAN_CERTUTIL%" (
    "%DIAN_CERTUTIL%" -urlcache -split -f "%DIAN_URL_INSTALL_PS1%" "%PS1%" >nul 2>&1
    if exist "%PS1%" set "OK_DL=1"
)
if "%OK_DL%"=="0" (
    "%DIAN_POWERSHELL%" -NoProfile -ExecutionPolicy Bypass -Command ^
      "$o=0; foreach($n in 'Tls','Tls11','Tls12'){try{$o=$o -bor [int][enum]::Parse([type][Net.SecurityProtocolType],$n)}catch{}}; if($o){try{[Net.ServicePointManager]::SecurityProtocol=$o}catch{}}; $c=New-Object System.Net.WebClient; $c.Headers.Add('User-Agent','ConsultaTercerosDIAN/1.0'); $c.DownloadFile('%DIAN_URL_INSTALL_PS1%','%PS1%')"
    if exist "%PS1%" set "OK_DL=1"
)
if "%OK_DL%"=="0" (
    echo.
    echo No se pudo descargar Install.ps1. Revisa la URL y la conexion.
    pause
    exit /b 1
)

"%DIAN_POWERSHELL%" -NoProfile -ExecutionPolicy Bypass -File "%PS1%" -ModoConsola
set "ERR=%ERRORLEVEL%"

echo.
if "%ERR%"=="0" (
    echo [Install.bat] Instalacion completada.
) else (
    echo [Install.bat] Instalacion con errores. Codigo: %ERR%
)

pause
exit /b %ERR%