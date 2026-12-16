@echo off
setlocal EnableExtensions
pushd "%~dp0"

if /I not "%~1"=="consola" if /I not "%~1"=="_sin_ventana" (
    if exist "%~dp0App\VBS\ConsultaTerceros_lanzador.vbs" (
        if exist "%SystemRoot%\System32\wscript.exe" (
            "%SystemRoot%\System32\wscript.exe" //nologo "%~dp0App\VBS\ConsultaTerceros_lanzador.vbs"
            popd
            exit /b 0
        )
    )
)

set "DIAN_ROOT=%CD%"
set "DIAN_POWERSHELL=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if not exist "%DIAN_POWERSHELL%" set "DIAN_POWERSHELL=powershell.exe"

set "SCRIPT=%DIAN_ROOT%\App\ConsultaTerceros.py"
set "PS1=%DIAN_ROOT%\App\PS\AsegurarEntorno.ps1"
set "CMDRUTAS=%DIAN_ROOT%\App\PS\asegurar_entorno.cmd"
set "DIAN_PY=python"
set "DIAN_PYW=pythonw"

if exist "%PS1%" (
    if /I "%~1"=="consola" (
        "%DIAN_POWERSHELL%" -NoProfile -ExecutionPolicy Bypass -File "%PS1%" -ModoConsola
    ) else (
        "%DIAN_POWERSHELL%" -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "%PS1%"
    )
    if errorlevel 1 exit /b 1
)

if exist "%CMDRUTAS%" call "%CMDRUTAS%"

if /I "%~1"=="consola" goto ModoConsola

set "VBS=%DIAN_ROOT%\App\VBS\ConsultaTerceros_inicio.vbs"
if exist "%SystemRoot%\System32\wscript.exe" (
    "%SystemRoot%\System32\wscript.exe" //nologo "%VBS%"
    popd
    exit /b 0
)

start "" "%DIAN_PYW%" "%SCRIPT%" --gui
popd
exit /b 0

:ModoConsola
if exist "%SystemRoot%\System32\chcp.com" "%SystemRoot%\System32\chcp.com" 65001 >nul 2>&1
"%DIAN_PY%" "%SCRIPT%"
pause
popd
exit /b 0