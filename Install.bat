@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"

:: Win8+: certutil o WebClient; PowerShell 5.1 en System32 (sin winget).
:: Solo se distribuye este .bat; descarga UN Install.ps1 (autocontenido) y lo ejecuta.
set "DIAN_RAW_BASE=https://raw.githubusercontent.com/priv8security/Herramientas-DIAN/refs/heads/main"
set "DIAN_URL_INSTALL_PS1=%DIAN_RAW_BASE%/App/PS/Install.ps1"

set "DIAN_POWERSHELL=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if not exist "%DIAN_POWERSHELL%" set "DIAN_POWERSHELL=powershell.exe"
set "DIAN_CERTUTIL=%SystemRoot%\System32\certutil.exe"

if exist "%SystemRoot%\System32\chcp.com" (
    "%SystemRoot%\System32\chcp.com" 65001 >nul 2>&1
)

set "RAIZ=%~dp0"
if "%RAIZ:~-1%"=="\" set "RAIZ=%RAIZ:~0,-1%"

:: Carpeta limpia: solo Install.bat (elimina restos de intentos previos u otros archivos sueltos).
if not exist "%RAIZ%\ConsultaTerceros.bat" (
    for %%F in ("%RAIZ%\*") do (
        if /i not "%%~nxF"=="Install.bat" (
            if exist "%%F\" (rd /s /q "%%F" 2>nul) else (del /f /q "%%F" 2>nul)
        )
    )
) else (
    del /f /q "%RAIZ%\Install.ps1" 2>nul
    del /f /q "%RAIZ%\UtilidadesNativas.ps1" 2>nul
    del /f /q "%RAIZ%\_Rutas.ps1" 2>nul
)

echo.
echo ===============================================
echo  Herramientas DIAN - Install.bat
echo  Descarga Install.ps1 en esta carpeta y clona el proyecto.
echo ===============================================
echo.

if "%DIAN_URL_INSTALL_PS1%"=="" (
    echo [Install.bat] Falta configurar DIAN_URL_INSTALL_PS1.
    pause
    exit /b 1
)

set "PS1=%RAIZ%\Install.ps1"
echo Descargando Install.ps1 ...
set "OK_DL=0"
if exist "%DIAN_CERTUTIL%" (
    "%DIAN_CERTUTIL%" -urlcache -split -f "%DIAN_URL_INSTALL_PS1%" "%PS1%" >nul 2>&1
    if exist "%PS1%" set "OK_DL=1"
)
if "%OK_DL%"=="0" (
    "%DIAN_POWERSHELL%" -NoProfile -ExecutionPolicy Bypass -Command ^
      "$o=0; foreach($n in 'Tls','Tls11','Tls12'){try{$o=$o -bor [int][enum]::Parse([type][Net.SecurityProtocolType],$n)}catch{}}; if($o){try{[Net.ServicePointManager]::SecurityProtocol=$o}catch{}}; $c=New-Object System.Net.WebClient; $c.Headers.Add('User-Agent','HerramientasDIAN/1.0'); $c.DownloadFile('%DIAN_URL_INSTALL_PS1%','%PS1%')"
    if exist "%PS1%" set "OK_DL=1"
)
if "%OK_DL%"=="0" (
    echo No se pudo descargar Install.ps1. Revisa antivirus, URL y conexion.
    pause
    exit /b 1
)

"%DIAN_POWERSHELL%" -NoProfile -ExecutionPolicy Bypass -Command ^
  "if(Test-Path -LiteralPath '%PS1%'){ Unblock-File -LiteralPath '%PS1%' -ErrorAction SilentlyContinue }"

"%DIAN_POWERSHELL%" -NoProfile -ExecutionPolicy Bypass -File "%PS1%" -ModoConsola
set "ERR=%ERRORLEVEL%"

if "%ERR%"=="0" (
    echo.
    echo [Install.bat] Instalacion completada. Eliminando instalador...
    start "" /min cmd /c "ping 127.0.0.1 -n 2 >nul & del /f /q "%PS1%" & del /f /q "%~f0""
    endlocal
    exit /b 0
)

echo.
echo [Install.bat] Instalacion con errores. Codigo: %ERR%
echo Se conservan Install.bat e Install.ps1 para reintentar.
pause
exit /b %ERR%