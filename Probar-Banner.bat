@echo off
setlocal EnableExtensions
pushd "%~dp0"
python "App\probar_banner_gui.py"
set "DIAN_RC=%ERRORLEVEL%"
if %DIAN_RC% equ 0 (
    echo OK — Banner visible en la prueba de GUI.
) else (
    echo FALLO — Banner no visible ^(codigo %DIAN_RC%^).
)
popd
exit /b %DIAN_RC%