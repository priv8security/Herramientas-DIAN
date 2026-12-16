# Versiones y URLs compartidas (Check.bat / AsegurarEntorno.ps1 / caché de instaladores).

$script:DianVersionPython = "3.13.11"
$script:DianNombreInstaladorPython = "python-$($script:DianVersionPython)-amd64.exe"
$script:DianUrlInstaladorPython = "https://www.python.org/ftp/python/$($script:DianVersionPython)/$($script:DianNombreInstaladorPython)"

$script:DianVersionGit = "2.47.1.2"
$script:DianTagGit = "v2.47.1.windows.2"
$script:DianNombreInstaladorGit = "Git-$($script:DianVersionGit)-64-bit.exe"
$script:DianUrlInstaladorGit = "https://github.com/git-for-windows/git/releases/download/$($script:DianTagGit)/$($script:DianNombreInstaladorGit)"
