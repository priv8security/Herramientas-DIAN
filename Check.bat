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

echo.
echo ===============================================
echo  Herramientas DIAN - Check.bat
echo  Comprueba Python y Git (instala con UAC si faltan),
echo  librerias pip, .env y cache. Install.bat solo la 1.a vez (no se exige aqui).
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