@echo off
setlocal
cd /d "%~dp0"

set "DIAN_PY="
if exist "App\PS\asegurar_entorno.cmd" call "App\PS\asegurar_entorno.cmd"
if not defined DIAN_PY set "DIAN_PY=python"
if /i "%~1"=="consola" (
    "%DIAN_PY%" "App\ConsultaTerceros.py" --probar-error
    if exist "%~dp0App\PS\Pausa-Consola.ps1" (
        powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0App\PS\Pausa-Consola.ps1"
    ) else (
        pause
    )
) else (
    "%DIAN_PY%" "App\ConsultaTerceros.py" --probar-error --gui
)
endlocal