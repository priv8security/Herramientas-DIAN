# Si existe git-commit-msg.txt en la raíz del repo, hace add (sin .env local) y commit.
# Lo invoca Publicar-Main.bat antes de push. Con -Publicar incluye CheckForUpdates.txt.
param([switch]$Publicar)
$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "_Rutas.ps1")
$oRaiz = $script:DianRaiz
$oMsg = Join-Path $oRaiz "git-commit-msg.txt"
$oGit = "C:\Program Files\Git\cmd\git.exe"
if (-not (Test-Path -LiteralPath $oGit)) {
    $oCmd = Get-Command git -ErrorAction SilentlyContinue
    if ($oCmd -and $oCmd.Source) { $oGit = $oCmd.Source }
    else { exit 0 }
}
if (-not (Test-Path -LiteralPath $oMsg)) { exit 0 }
Set-Location -LiteralPath $oRaiz
& $oGit add -A
$oExcluir = @(".env", "git-commit-msg.txt")
if (-not $Publicar) {
    $oExcluir += "CheckForUpdates.txt"
}
& $oGit reset HEAD -- @oExcluir 2>$null | Out-Null
Get-ChildItem -LiteralPath (Join-Path $oRaiz "Log") -Filter "*.log" -File -ErrorAction SilentlyContinue | ForEach-Object {
    $oRel = "Log/" + $_.Name
    $oTracked = & $oGit ls-files -- $oRel 2>$null
    if ($oTracked) {
        cmd /c "`"$oGit`" rm --cached -f -- `"$oRel`" 2>nul"
    }
}
Get-ChildItem -LiteralPath (Join-Path $oRaiz "BK") -File -ErrorAction SilentlyContinue | Where-Object {
    $_.Name -ne ".gitkeep"
} | ForEach-Object {
    $oRel = "BK/" + $_.Name
    $oTracked = & $oGit ls-files -- $oRel 2>$null
    if ($oTracked) {
        cmd /c "`"$oGit`" rm --cached -f -- `"$oRel`" 2>nul"
    }
}
& $oGit diff --cached --quiet
if ($LASTEXITCODE -eq 0) {
    Remove-Item -LiteralPath $oMsg -Force -ErrorAction SilentlyContinue
    exit 0
}
& $oGit -c user.name=priv8security -c user.email=priv8security@users.noreply.github.com commit -F $oMsg
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Remove-Item -LiteralPath $oMsg -Force -ErrorAction SilentlyContinue
exit 0
