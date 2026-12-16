@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"

:: Lanzador: descarga Install.ps1 y lo ejecuta (permisos / Bypass). No forma parte del proyecto instalado.
:: Al iniciar: solo debe quedar este archivo en la carpeta; el resto se borra.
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

for %%F in ("%RAIZ%\*") do (
    if /i not "%%~nxF"=="Install.bat" (
        if exist "%%F\" (rd /s /q "%%F" 2>nul) else (del /f /q "%%F" 2>nul)
    )
)

echo.
echo ===============================================
echo  Herramientas DIAN - Install.bat
echo  Descarga y ejecuta Install.ps1 (instalacion real).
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

:: GitHub entrega UTF-8 sin BOM; PowerShell 5.1 debe leer el .ps1 con BOM para no romper tildes ni titulos.
"%DIAN_POWERSHELL%" -NoProfile -ExecutionPolicy Bypass -Command ^
  "$p='%PS1%'; $b=[IO.File]::ReadAllBytes($p); $u=New-Object System.Text.UTF8Encoding $false; $t=$u.GetString($b); $ub=New-Object System.Text.UTF8Encoding $true; [IO.File]::WriteAllText($p,$t,$ub)"

"%DIAN_POWERSHELL%" -NoProfile -ExecutionPolicy Bypass -Command ^
  "if(Test-Path -LiteralPath '%PS1%'){ Unblock-File -LiteralPath '%PS1%' -ErrorAction SilentlyContinue }"

"%DIAN_POWERSHELL%" -NoProfile -ExecutionPolicy Bypass -File "%PS1%" -ModoConsola
set "ERR=%ERRORLEVEL%"

echo.
if "%ERR%"=="0" (
    del /f /q "%PS1%" 2>nul
    echo [Install.bat] Listo.
    start "" /min cmd /c "ping 127.0.0.1 -n 2 >nul & del /f /q "%~f0""
    exit /b 0
) else (
    echo [Install.bat] Error en la instalacion. Codigo: %ERR%
    echo Conserva Install.bat e Install.ps1 para reintentar.
    pause
)
exit /b %ERR%