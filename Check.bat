@echo off
setlocal
cd /d "%~dp0"

:: Win8+: solo System32\WindowsPowerShell\v1.0\powershell.exe
if exist "%SystemRoot%\System32\chcp.com" (
    "%SystemRoot%\System32\chcp.com" 65001 >nul 2>&1
)

set "DIAN_POWERSHELL=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if not exist "%DIAN_POWERSHELL%" set "DIAN_POWERSHELL=powershell.exe"

set "PS1=%~dp0App\PS\ComprobarEntorno.ps1"
if not exist "%PS1%" (
    echo No se encuentra App\PS\ComprobarEntorno.ps1
    pause
    exit /b 1
)

:: Una sola elevación UAC (argumento interno _elev; no usar en manual).
if /I not "%~1"=="_elev" (
    net session >nul 2>&1
    if errorlevel 1 (
        echo.
        echo ===============================================
        echo  Herramientas DIAN - Check.bat
        echo  Se pedira permiso de administrador UAC.
        echo ===============================================
        echo.
        "%DIAN_POWERSHELL%" -NoProfile -ExecutionPolicy Bypass -File "%~dp0App\PS\ElevarCheck.ps1" -RutaCheckBat "%~f0"
        exit /b %ERRORLEVEL%
    )
)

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
exit /b %ERR%