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
echo Commit pendiente (si hay git-commit-msg.txt)...
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0App\PS\Commit-Pendiente-Si-Hay.ps1"
set "ERR=%ERRORLEVEL%"
if not "%ERR%"=="0" (
    echo [ERROR] Commit pendiente fallo. Codigo %ERR%
    pause
    exit /b %ERR%
)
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