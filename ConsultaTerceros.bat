@echo off
setlocal
cd /d "%~dp0"

set "DIAN_POWERSHELL=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if not exist "%DIAN_POWERSHELL%" set "DIAN_POWERSHELL=powershell.exe"

set "SCRIPT=%~dp0App\ConsultaTerceros.py"

set "PS1=%~dp0App\PS\AsegurarEntorno.ps1"
set "DIAN_PY=python"
set "DIAN_PYW=pythonw"

if exist "%PS1%" (
    if /I "%~1"=="consola" (
        "%DIAN_POWERSHELL%" -NoProfile -ExecutionPolicy Bypass -File "%PS1%" -ModoConsola
    ) else (
        "%DIAN_POWERSHELL%" -NoProfile -ExecutionPolicy Bypass -File "%PS1%"
    )
    if errorlevel 1 exit /b 1
)

set "CMDRUTAS=%~dp0App\PS\asegurar_entorno.cmd"
if exist "%CMDRUTAS%" call "%CMDRUTAS%"

if /I "%~1"=="consola" (
    if exist "%SystemRoot%\System32\chcp.com" (
        "%SystemRoot%\System32\chcp.com" 65001 >nul 2>&1
    )
    "%DIAN_PY%" "%SCRIPT%"
    pause
    exit /b
)

set "VBS=%~dp0App\VBS\ConsultaTerceros_inicio.vbs"

if exist "%SystemRoot%\System32\wscript.exe" (
    "%SystemRoot%\System32\wscript.exe" //nologo "%VBS%"
    exit /b
)

start "" "%DIAN_PYW%" "%SCRIPT%" --gui
exit /b