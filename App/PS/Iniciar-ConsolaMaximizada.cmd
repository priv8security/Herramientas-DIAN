@echo off
REM Uso: call Iniciar-ConsolaMaximizada.cmd "ruta\script.bat" [args...]
REM El .bat llamador debe omitir esta llamada si su %%1 ya es __DIAN_MAX__.
setlocal EnableExtensions
if "%~1"=="" exit /b 1
set "DIAN_LAUNCH_BAT=%~1"
shift
start "" /MAX %ComSpec% /c call "%DIAN_LAUNCH_BAT%" __DIAN_MAX__ %*
exit /b 2