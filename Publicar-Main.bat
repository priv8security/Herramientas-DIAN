@echo off
setlocal
cd /d "%~dp0"

set "GIT=%SystemRoot%\System32\where.exe" git 2>nul
if not exist "C:\Program Files\Git\cmd\git.exe" (
    echo No se encuentra Git. Instálalo o ajusta la ruta en este .bat.
    pause
    exit /b 1
)
set "GIT=C:\Program Files\Git\cmd\git.exe"

echo Publicando rama main en GitHub (Herramientas-DIAN)...
"%GIT%" status -sb
echo.
"%GIT%" push origin main
set "ERR=%ERRORLEVEL%"
echo.
if "%ERR%"=="0" (
    echo [OK] Cambios en origin/main
) else (
    echo [ERROR] Codigo %ERR%. Comprueba login en GitHub.
)
pause
exit /b %ERR%