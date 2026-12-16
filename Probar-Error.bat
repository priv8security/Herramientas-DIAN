@echo off
setlocal
cd /d "%~dp0"

set "DIAN_PY="
if exist "App\PS\asegurar_entorno.cmd" call "App\PS\asegurar_entorno.cmd"
if not defined DIAN_PY set "DIAN_PY=python"
if /i "%~1"=="consola" (
    "%DIAN_PY%" "App\ConsultaTerceros.py" --probar-error
    pause
) else (
    "%DIAN_PY%" "App\ConsultaTerceros.py" --probar-error --gui
)
endlocal