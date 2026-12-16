@echo off
setlocal
cd /d "%~dp0"

set "GIT=%SystemRoot%\System32\where.exe" git 2>nul
if not exist "C:\Program Files\Git\cmd\git.exe" (
    echo No se encuentra Git. Instálalo o ajusta la ruta en este .bat.
    call :PausaConsola
    exit /b 1
)
set "GIT=C:\Program Files\Git\cmd\git.exe"
set "PS=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if not exist "%PS%" set "PS=powershell.exe"
set "PS_PAUSA=%~dp0App\PS\Pausa-Consola.ps1"

echo Publicando rama main en GitHub (Herramientas-DIAN)...
"%GIT%" status -sb
echo.
echo Version publicada en CheckForUpdates.txt para clientes...
"%PS%" -NoProfile -ExecutionPolicy Bypass -File "%~dp0App\PS\Preparar-Senal-Actualizacion.ps1"
set "ERR=%ERRORLEVEL%"
if not "%ERR%"=="0" (
    echo [ERROR] No se pudo preparar CheckForUpdates.txt. Codigo %ERR%
    call :PausaConsola
    exit /b %ERR%
)
echo.
echo Commit pendiente (si hay git-commit-msg.txt)...
"%PS%" -NoProfile -ExecutionPolicy Bypass -File "%~dp0App\PS\Commit-Pendiente-Si-Hay.ps1" -Publicar
set "ERR=%ERRORLEVEL%"
if not "%ERR%"=="0" (
    echo [ERROR] Commit pendiente fallo. Codigo %ERR%
    "%PS%" -NoProfile -ExecutionPolicy Bypass -File "%~dp0App\PS\Restaurar-CheckForUpdates-Local.ps1"
    call :PausaConsola
    exit /b %ERR%
)
echo.
"%GIT%" push origin main
set "ERR=%ERRORLEVEL%"
echo.
"%PS%" -NoProfile -ExecutionPolicy Bypass -File "%~dp0App\PS\Restaurar-CheckForUpdates-Local.ps1"
if "%ERR%"=="0" (
    echo [OK] Cambios en origin/main. Los clientes veran aviso de nueva version al abrir ConsultaTerceros.
) else (
    echo [ERROR] Codigo %ERR%. Comprueba login en GitHub.
)
call :PausaConsola
exit /b %ERR%

:PausaConsola
if exist "%PS_PAUSA%" (
    "%PS%" -NoProfile -ExecutionPolicy Bypass -File "%PS_PAUSA%"
) else (
    pause
)
exit /b 0