' Launch wall_serve.py completely without a console window.
' Double-click this file (or run: wscript start.vbs).
Option Explicit
Dim fso, shell, baseDir, projectRoot, pyw, script, extras, a, q, cmd
Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")

baseDir = fso.GetParentFolderName(WScript.ScriptFullName)
projectRoot = fso.GetParentFolderName(fso.GetParentFolderName(baseDir))
pyw = fso.BuildPath(projectRoot, ".venv\Scripts\pythonw.exe")
script = fso.BuildPath(baseDir, "wall_serve.py")

If Not fso.FileExists(pyw) Then
    MsgBox "pythonw.exe not found:" & vbCrLf & pyw, 16, "wallhaven"
    WScript.Quit 1
End If
If Not fso.FileExists(script) Then
    MsgBox "wall_serve.py not found:" & vbCrLf & script, 16, "wallhaven"
    WScript.Quit 1
End If

q = Chr(34)
extras = ""
For Each a In WScript.Arguments
    extras = extras & " " & q & a & q
Next

shell.CurrentDirectory = baseDir
cmd = q & pyw & q & " " & q & script & q & extras
shell.Run cmd, 0, False
