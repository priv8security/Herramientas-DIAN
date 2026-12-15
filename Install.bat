@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"

:: Win8+: certutil o WebClient; PowerShell 5.1 en System32 (sin winget).
:: Base raw del repo en GitHub (rama main). Los .ps1 de arranque se guardan EN ESTA CARPETA (raiz).
set "DIAN_RAW_BASE=https://raw.githubusercontent.com/priv8security/Herramientas-DIAN/refs/heads/main"

set "DIAN_POWERSHELL=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if not exist "%DIAN_POWERSHELL%" set "DIAN_POWERSHELL=powershell.exe"
set "DIAN_CERTUTIL=%SystemRoot%\System32\certutil.exe"

if exist "%SystemRoot%\System32\chcp.com" (
    "%SystemRoot%\System32\chcp.com" 65001 >nul 2>&1
)

set "RAIZ=%~dp0"
if "%RAIZ:~-1%"=="\" set "RAIZ=%RAIZ:~0,-1%"

echo.
echo ===============================================
echo  Herramientas DIAN - Install.bat
echo  Descarga scripts de arranque en esta carpeta y clona el proyecto.
echo ===============================================
echo.

if "%DIAN_RAW_BASE%"=="" (
    echo [Install.bat] Falta configurar DIAN_RAW_BASE al inicio de este archivo.
    pause
    exit /b 1
)

echo Descargando scripts de arranque en la raiz ^(sin crear App\PS^) ...
call :DIAN_DESCARGA "%DIAN_RAW_BASE%/App/PS/Install.ps1"           "%RAIZ%\Install.ps1"
call :DIAN_DESCARGA "%DIAN_RAW_BASE%/App/PS/UtilidadesNativas.ps1" "%RAIZ%\UtilidadesNativas.ps1"
call :DIAN_DESCARGA "%DIAN_RAW_BASE%/App/PS/_Rutas.ps1"            "%RAIZ%\_Rutas.ps1"

set "FALTAN=0"
for %%F in (Install.ps1 UtilidadesNativas.ps1 _Rutas.ps1) do (
    if not exist "%RAIZ%\%%F" (
        echo [ERROR] Falta %%F en la raiz. Revisa antivirus / conexion.
        set "FALTAN=1"
    )
)
if not "!FALTAN!"=="0" (
    echo.
    echo Si el antivirus bloqueo un .ps1, restáuralo desde la cuarentena o
    echo añade exclusion para esta carpeta y vuelve a ejecutar Install.bat.
    pause
    exit /b 1
)

echo Desbloqueando archivos descargados ^(zonas de Internet^) ...
"%DIAN_POWERSHELL%" -NoProfile -ExecutionPolicy Bypass -Command ^
  "$r='%RAIZ%'; foreach($n in 'Install.ps1','UtilidadesNativas.ps1','_Rutas.ps1'){ $p=Join-Path $r $n; if(Test-Path -LiteralPath $p){ Unblock-File -LiteralPath $p -ErrorAction SilentlyContinue } }"

set "PS1=%RAIZ%\Install.ps1"
"%DIAN_POWERSHELL%" -NoProfile -ExecutionPolicy Bypass -File "%PS1%" -ModoConsola
set "ERR=%ERRORLEVEL%"

echo.
if "%ERR%"=="0" (
    echo [Install.bat] Instalacion completada.
) else (
    echo [Install.bat] Instalacion con errores. Codigo: %ERR%
)

pause
exit /b %ERR%

:DIAN_DESCARGA
set "URL_DL=%~1"
set "RUTA_DEST=%~2"
set "OK_DL=0"
if exist "%DIAN_CERTUTIL%" (
    "%DIAN_CERTUTIL%" -urlcache -split -f "%URL_DL%" "%RUTA_DEST%" >nul 2>&1
    if exist "%RUTA_DEST%" set "OK_DL=1"
)
if "%OK_DL%"=="0" (
    "%DIAN_POWERSHELL%" -NoProfile -ExecutionPolicy Bypass -Command ^
      "$o=0; foreach($n in 'Tls','Tls11','Tls12'){try{$o=$o -bor [int][enum]::Parse([type][Net.SecurityProtocolType],$n)}catch{}}; if($o){try{[Net.ServicePointManager]::SecurityProtocol=$o}catch{}}; $c=New-Object System.Net.WebClient; $c.Headers.Add('User-Agent','HerramientasDIAN/1.0'); $c.DownloadFile('%URL_DL%','%RUTA_DEST%')"
    if exist "%RUTA_DEST%" set "OK_DL=1"
)
if "%OK_DL%"=="0" (
    echo [Install.bat] No se pudo descargar: %URL_DL%
    exit /b 0
)
for %%A in ("%RUTA_DEST%") do echo   OK %%~nxA ^(%%~zA bytes^)
exit /b 0