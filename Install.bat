@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"

:: Lanzador: descarga Install.ps1 y lo ejecuta (permisos / Bypass). No forma parte del proyecto instalado.
:: No borrar carpetas del disco: cerraria ventanas del Explorador que el usuario tenga abiertas.
set "DIAN_RAW_BASE=https://raw.githubusercontent.com/priv8security/Herramientas-DIAN/refs/heads/main"
set "DIAN_URL_INSTALL_PS1=%DIAN_RAW_BASE%/App/PS/Install.ps1"
set "DIAN_URL_REPARAR_PS1=%DIAN_RAW_BASE%/App/PS/Install-RepararEncoding.ps1"

set "DIAN_POWERSHELL=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if not exist "%DIAN_POWERSHELL%" set "DIAN_POWERSHELL=powershell.exe"
set "DIAN_CERTUTIL=%SystemRoot%\System32\certutil.exe"

if exist "%SystemRoot%\System32\chcp.com" (
    "%SystemRoot%\System32\chcp.com" 65001 >nul 2>&1
)

set "RAIZ=%~dp0"
if "%RAIZ:~-1%"=="\" set "RAIZ=%RAIZ:~0,-1%"

if /I "%~1"=="REINSTALAR" set "DIAN_REINSTALAR=1"

if exist "%RAIZ%\App\ConsultaTerceros.py" if /I not "%~1"=="REINSTALAR" (
    echo.
    echo [Install.bat] El programa ya esta instalado en esta carpeta.
    echo             Abra ConsultaTerceros.bat  ^(no vuelva a ejecutar Install.bat^).
    echo             Para reinstalar de forma explicita: Install.bat REINSTALAR
    echo.
    pause
    exit /b 0
)
if exist "%RAIZ%\.git" if /I not "%~1"=="REINSTALAR" (
    echo.
    echo [Install.bat] Hay repositorio git aqui. Install.bat no se ejecutara por error.
    echo             Use ConsultaTerceros.bat o actualice desde la aplicacion.
    echo             Reinstalacion forzada: Install.bat REINSTALAR
    echo.
    pause
    exit /b 0
)

REM Solo restos del bootstrap (nunca rd /s /q: cerraria ventanas del Explorador abiertas).
del /f /q "%RAIZ%\Install.ps1" 2>nul
del /f /q "%RAIZ%\Install-RepararEncoding.ps1" 2>nul

if not exist "%RAIZ%\App\ConsultaTerceros.py" if not exist "%RAIZ%\.git" (
    echo [Install.bat] Use una carpeta dedicada para la instalacion cuando pueda.
    echo             Este script no borra otras carpetas ni archivos sueltos.
)

echo.
echo ===============================================
echo  Herramientas DIAN - Install.bat
echo  Descarga y ejecuta Install.ps1 (instalacion real).
echo ===============================================
echo.

if "%DIAN_URL_INSTALL_PS1%"=="" (
    echo [Install.bat] Falta configurar DIAN_URL_INSTALL_PS1.
    pause
    exit /b 1
)

set "PS1=%RAIZ%\Install.ps1"
set "REPARAR=%RAIZ%\Install-RepararEncoding.ps1"
for %%I in ("%PS1%") do set "PS1_SHORT=%%~sI"
for %%I in ("%REPARAR%") do set "REPARAR_SHORT=%%~sI"
if not defined PS1_SHORT set "PS1_SHORT=%PS1%"
if not defined REPARAR_SHORT set "REPARAR_SHORT=%REPARAR%"

echo Descargando Install.ps1 ...
set "OK_DL=0"
if exist "%DIAN_CERTUTIL%" (
    "%DIAN_CERTUTIL%" -urlcache -split -f "%DIAN_URL_REPARAR_PS1%" "%REPARAR%" >nul 2>&1
    "%DIAN_CERTUTIL%" -urlcache -split -f "%DIAN_URL_INSTALL_PS1%" "%PS1%" >nul 2>&1
    if exist "%PS1%" set "OK_DL=1"
)
if "%OK_DL%"=="0" (
    "%DIAN_POWERSHELL%" -NoProfile -ExecutionPolicy Bypass -Command "$o=0;foreach($n in 'Tls','Tls11','Tls12'){try{$o=$o -bor [int][enum]::Parse([type][Net.SecurityProtocolType],$n)}catch{}};if($o){try{[Net.ServicePointManager]::SecurityProtocol=$o}catch{}};$c=New-Object System.Net.WebClient;$c.Headers.Add('User-Agent','HerramientasDIAN/1.0');$c.DownloadFile('%DIAN_URL_REPARAR_PS1%','%REPARAR_SHORT%');$c.DownloadFile('%DIAN_URL_INSTALL_PS1%','%PS1_SHORT%');"
    if exist "%PS1%" set "OK_DL=1"
)
if "%OK_DL%"=="0" (
    echo No se pudo descargar Install.ps1. Revisa antivirus, URL y conexion.
    pause
    exit /b 1
)

if exist "%REPARAR%" (
    "%DIAN_POWERSHELL%" -NoProfile -ExecutionPolicy Bypass -File "%REPARAR_SHORT%" -RutaPs1 "%PS1_SHORT%"
    del /f /q "%REPARAR%" 2>nul
) else (
    echo [Install.bat] AVISO: sin Install-RepararEncoding.ps1; publica main actualizado en GitHub.
)

"%DIAN_POWERSHELL%" -NoProfile -ExecutionPolicy Bypass -Command "if(Test-Path -LiteralPath '%PS1_SHORT%'){Unblock-File -LiteralPath '%PS1_SHORT%' -ErrorAction SilentlyContinue}"

set "PS1_ARGS=-ModoConsola"
if defined DIAN_REINSTALAR set "PS1_ARGS=%PS1_ARGS% -Reinstalar"
"%DIAN_POWERSHELL%" -NoProfile -ExecutionPolicy Bypass -File "%PS1_SHORT%" %PS1_ARGS%
set "ERR=%ERRORLEVEL%"

echo.
if "%ERR%"=="0" (
    del /f /q "%PS1%" 2>nul
    echo [Install.bat] Listo.
    start "" /min cmd /c "ping 127.0.0.1 -n 2 >nul & del /f /q "%~f0""
    exit /b 0
) else (
    echo [Install.bat] Error en la instalacion. Codigo: %ERR%
    echo Conserva Install.bat e Install.ps1 para reintentar.
    pause
)
exit /b %ERR%