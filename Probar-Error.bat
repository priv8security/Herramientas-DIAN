@echo off
setlocal
cd /d "%~dp0"

call "%~dp0App\PS\Iniciar-ConsolaMaximizada.cmd" "%~f0" %*
if errorlevel 2 exit /b 0
if /I "%~1"=="__DIAN_MAX__" shift
set "DIAN_PY="
if exist "App\PS\asegurar_entorno.cmd" call "App\PS\asegurar_entorno.cmd"
if not defined DIAN_PY set "DIAN_PY=python"
if /i "%~1"=="consola" (
  "%DIAN_PY%" "App\ConsultaTerceros.py" --probar-error
) else (
  "%DIAN_PY%" "App\ConsultaTerceros.py" --probar-error --gui
)
endlocal