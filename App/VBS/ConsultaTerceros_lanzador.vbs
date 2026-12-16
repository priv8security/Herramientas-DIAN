' Abre ConsultaTerceros.bat sin ventana CMD visible (doble clic en el .bat).
Dim oFs, oDirRaiz, oBat, oShell
Set oFs = CreateObject("Scripting.FileSystemObject")
oDirRaiz = oFs.GetParentFolderName(oFs.GetParentFolderName(WScript.ScriptFullName))
oBat = oFs.BuildPath(oDirRaiz, "ConsultaTerceros.bat")
Set oShell = CreateObject("WScript.Shell")
oShell.CurrentDirectory = oDirRaiz
oShell.Run "cmd /c """ & oBat & """ _sin_ventana", 0, False