# ASCII only. Deja Install.ps1 en UTF-8 con un solo BOM para PowerShell 5.1.
param(
    [Parameter(Mandatory = $true)][string]$RutaPs1
)

$oRuta = [System.IO.Path]::GetFullPath($RutaPs1)
if (-not (Test-Path -LiteralPath $oRuta)) {
    throw "No existe: $oRuta"
}

$oBytes = [System.IO.File]::ReadAllBytes($oRuta)
while ($oBytes.Length -ge 3 -and $oBytes[0] -eq 0xEF -and $oBytes[1] -eq 0xBB -and $oBytes[2] -eq 0xBF) {
    if ($oBytes.Length -eq 3) {
        $oBytes = [byte[]]@()
        break
    }
    $oBytes = $oBytes[3..($oBytes.Length - 1)]
}

$oUtf8 = New-Object System.Text.UTF8Encoding $false
$oTexto = $oUtf8.GetString($oBytes).TrimStart([char]0xFEFF)
$oUtf8Bom = New-Object System.Text.UTF8Encoding $true
[System.IO.File]::WriteAllText($oRuta, $oTexto, $oUtf8Bom)