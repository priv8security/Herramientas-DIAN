@echo off
setlocal
cd /d "%~dp0"
if not exist "C:\Program Files\Git\cmd\git.exe" (
    echo No se encuentra Git.
    pause
    exit /b 1
)
set "GIT=C:\Program Files\Git\cmd\git.exe"
"%GIT%" config core.hooksPath .githooks
echo [OK] hooksPath=.githooks
echo Al hacer push, si existe git-commit-msg.txt se hara commit automatico antes de subir.
echo Solo necesitas una vez; luego: git push origin main
pause