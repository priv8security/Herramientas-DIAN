@echo off
setlocal
cd /d "%~dp0"

if /I "%~1"=="__DIAN_MAX__" shift
if /I "%~1"=="consola" if not defined DIAN_CONSOLA_MAX (
    start "" /MAX "%ComSpec%" /c "set DIAN_CONSOLA_MAX=1& call "%~f0" __DIAN_MAX__ consola"
    exit /b 0
)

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