@echo off
setlocal EnableExtensions
if /I "%~1"=="__DIAN_MAX__" exit /b 0
if "%~1"=="" exit /b 1
set "DIAN_LAUNCH_BAT=%~1"
shift
start "" /MAX %ComSpec% /c call "%DIAN_LAUNCH_BAT%" __DIAN_MAX__ %*
exit /b 2