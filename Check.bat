@echo off
setlocal EnableExtensions
pushd "%~dp0"

if /I not "%~1"=="__DIAN_MAX__" (
    call "%~dp0App\PS\Iniciar-ConsolaMaximizada.cmd" "%~f0" %*
    if errorlevel 2 exit /b 0
) else (
    shift
)

set "DIAN_ROOT=%CD%"
set "PS_CHECK=%DIAN_ROOT%\App\PS\ComprobarEntorno.ps1"
set "PS_UAC=%DIAN_ROOT%\App\PS\AbrirCheckElevado.ps1"
set "DIAN_POWERSHELL=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if not exist "%DIAN_POWERSHELL%" set "DIAN_POWERSHELL=powershell.exe"

if not exist "%PS_CHECK%" goto FaltaPs1

if /I "%~1"=="_run" goto HacerCheck

net session >nul 2>&1
if %errorlevel%==0 goto HacerCheck

if not exist "%PS_UAC%" goto FaltaUac

cls
echo.
echo  ===============================================
echo   Herramientas DIAN - Check.bat
echo  ===============================================
echo.
echo  Windows pedira permiso UAC.
echo  Acepte: se abrira una ventana NEGRA de CMD con
echo  todo el proceso. Espere hasta "Pulse una tecla".
echo.
echo  (Esta ventana solo gestiona UAC; el trabajo va en la otra.)
echo.
"%DIAN_POWERSHELL%" -NoProfile -ExecutionPolicy Bypass -File "%PS_UAC%" -RutaBat "%~f0" -Carpeta "%DIAN_ROOT%"
set "ERR=%ERRORLEVEL%"
if %ERR%==0 goto SalirOk
echo.
echo [Check.bat] No se completo. Codigo %ERR%.
echo Si cancelo UAC, intente de nuevo.
pause
popd
exit /b %ERR%

:SalirOk
popd
exit /b 0

:HacerCheck
title Herramientas DIAN - Check
cls
echo.
echo  ===============================================
echo   Herramientas DIAN - Check (en esta consola)
echo  ===============================================
echo   Carpeta: %DIAN_ROOT%
echo.
net session >nul 2>&1
if %errorlevel%==0 goto TieneAdmin
echo   [AVISO] Sin administrador; puede fallar cache o instalacion.
goto SigueCheck

:TieneAdmin
echo   Permisos: administrador OK

:SigueCheck
echo.
echo  Comprobando Python, pip, Git y .env...
echo.
"%DIAN_POWERSHELL%" -NoProfile -ExecutionPolicy Bypass -File "%PS_CHECK%" -ModoConsola
set "ERR=%ERRORLEVEL%"
echo.
echo  -----------------------------------------------
if not "%ERR%"=="0" goto CheckMal
echo  [OK] Check terminado correctamente.
goto CheckFin

:CheckMal
echo  [ERROR] Check con problemas. Codigo: %ERR%

:CheckFin
echo  -----------------------------------------------
echo.
pause
popd
exit /b %ERR%

:FaltaPs1
echo [ERROR] No se encuentra App\PS\ComprobarEntorno.ps1
echo         %DIAN_ROOT%
pause
popd
exit /b 1

:FaltaUac
echo [ERROR] No se encuentra App\PS\AbrirCheckElevado.ps1
pause
popd
exit /b 1