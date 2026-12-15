' Solo ventana del menú, sin consola CMD
Set oFs = CreateObject("Scripting.FileSystemObject")
oDirVbs = oFs.GetParentFolderName(WScript.ScriptFullName)
oDirApp = oFs.GetParentFolderName(oDirVbs)
oScript = oFs.BuildPath(oDirApp, "ConsultaTerceros.py")

Set oShell = CreateObject("Wscript.Shell")
oPythonw = oShell.ExpandEnvironmentStrings("%DIAN_PYW%")
If oPythonw = "%DIAN_PYW%" Or oPythonw = "" Then oPythonw = "pythonw"

oCmd = """" & oPythonw & """ """ & oScript & """ --gui"
On Error Resume Next
oShell.Run oCmd, 0, False
If Err.Number <> 0 Then
    Err.Clear
    oShell.Run "pythonw """ & oScript & """ --gui", 0, False
End If