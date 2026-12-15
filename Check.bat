@echo off
setlocal
pushd "%~dp0"

set "DIAN_ROOT=%CD%"
set "PS1=%DIAN_ROOT%\App\PS\ComprobarEntorno.ps1"
set "PS_ELEVAR=%DIAN_ROOT%\App\PS\ElevarCheck.ps1"

if exist "%SystemRoot%\System32\chcp.com" (
    "%SystemRoot%\System32\chcp.com" 65001 >nul 2>&1
)

set "DIAN_POWERSHELL=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if not exist "%DIAN_POWERSHELL%" set "DIAN_POWERSHELL=powershell.exe"

if not exist "%PS1%" (
    echo No se encuentra App\PS\ComprobarEntorno.ps1
    echo Carpeta: %DIAN_ROOT%
    pause
    popd
    exit /b 1
)

if /I "%~1"=="_run" goto EjecutarCheck

net session >nul 2>&1
if errorlevel 1 goto PedirUac

goto EjecutarCheck

:PedirUac
echo.
echo ===============================================
echo  Herramientas DIAN - Check.bat
echo  Se pedira permiso de administrador UAC.
echo  La comprobacion se abrira en una ventana nueva.
echo ===============================================
echo.
"%DIAN_POWERSHELL%" -NoProfile -ExecutionPolicy Bypass -File "%PS_ELEVAR%" -RutaCheckBat "%~f0" -CarpetaRaiz "%DIAN_ROOT%"
set "ERR=%ERRORLEVEL%"
if not "%ERR%"=="0" (
    echo.
    echo [Check.bat] No se pudo elevar o hubo error. Codigo: %ERR%
    echo Si cancelo UAC, ejecute de nuevo y acepte el permiso.
    pause
)
popd
exit /b %ERR%

:EjecutarCheck
echo.
echo ===============================================
echo  Herramientas DIAN - Check.bat
echo  Python, pip, Git, .env y cache.
echo ===============================================
echo.

"%DIAN_POWERSHELL%" -NoProfile -ExecutionPolicy Bypass -File "%PS1%" -ModoConsola
set "ERR=%ERRORLEVEL%"

echo.
if "%ERR%"=="0" (
    echo [Check.bat] Comprobacion terminada correctamente.
) else (
    echo [Check.bat] Comprobacion con errores. Codigo: %ERR%
)

pause
popd
exit /b %ERR%