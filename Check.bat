@echo off
setlocal
pushd "%~dp0"

set "DIAN_ROOT=%CD%"
set "PS_ENTRADA=%DIAN_ROOT%\App\PS\ElevarCheck.ps1"

if exist "%SystemRoot%\System32\chcp.com" (
    "%SystemRoot%\System32\chcp.com" 65001 >nul 2>&1
)

set "DIAN_POWERSHELL=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if not exist "%DIAN_POWERSHELL%" set "DIAN_POWERSHELL=powershell.exe"

if not exist "%DIAN_ROOT%\App\PS\ComprobarEntorno.ps1" (
    echo [ERROR] No se encuentra App\PS\ComprobarEntorno.ps1
    echo         Carpeta: %DIAN_ROOT%
    pause
    popd
    exit /b 1
)

if not exist "%PS_ENTRADA%" (
    echo [ERROR] No se encuentra App\PS\ElevarCheck.ps1
    pause
    popd
    exit /b 1
)

:: ElevarCheck eleva si hace falta y ejecuta EjecutarCheckAdmin (una ventana con pause al final).
"%DIAN_POWERSHELL%" -NoProfile -ExecutionPolicy Bypass -File "%PS_ENTRADA%" -CarpetaRaiz "%DIAN_ROOT%"
set "ERR=%ERRORLEVEL%"

if not "%ERR%"=="0" (
    echo.
    echo [Check.bat] Termino con codigo %ERR%
    pause
)

popd
exit /b %ERR%