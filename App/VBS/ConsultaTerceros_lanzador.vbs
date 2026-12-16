' Abre ConsultaTerceros.bat sin ventana CMD visible (doble clic en el .bat).
Dim oFs, oDirVbs, oDirApp, oDirRaiz, oBat, oShell
Set oFs = CreateObject("Scripting.FileSystemObject")
oDirVbs = oFs.GetParentFolderName(WScript.ScriptFullName)
oDirApp = oFs.GetParentFolderName(oDirVbs)
oDirRaiz = oFs.GetParentFolderName(oDirApp)
oBat = oFs.BuildPath(oDirRaiz, "ConsultaTerceros.bat")
Set oShell = CreateObject("WScript.Shell")
oShell.CurrentDirectory = oDirRaiz
oShell.Run "cmd /c """ & oBat & """ _sin_ventana", 0, False