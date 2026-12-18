' Silent Steam Launcher for EVO-RP (zero .cmd console window!)
' Automatically launches compiled EVO-RP.exe if present, otherwise runs from Python source.
Option Explicit
Dim sh, fso, dir, exePath, pywPath, i, cmd, arg
Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
dir = fso.GetParentFolderName(WScript.ScriptFullName)
exePath = dir & "\EVO-RP.exe"
parentExePath = fso.GetParentFolderName(dir) & "\EVO-RP.exe"
pywPath = dir & "\eifel_career_overlay.pyw"

' 1. Launch EVO-RP completely silently (window style 0 = hidden)
sh.CurrentDirectory = dir
If fso.FileExists(exePath) Then
    sh.Run """" & exePath & """", 0, False
ElseIf fso.FileExists(parentExePath) Then
    sh.CurrentDirectory = fso.GetParentFolderName(dir)
    sh.Run """" & parentExePath & """", 0, False
ElseIf fso.FileExists(pywPath) Then
    sh.Run "pythonw.exe """ & pywPath & """", 0, False
End If

' 2. Launch Assetto Corsa EVO (%command% passed by Steam) with zero console window
If WScript.Arguments.Count > 0 Then
    cmd = ""
    For i = 0 To WScript.Arguments.Count - 1
        arg = WScript.Arguments(i)
        If InStr(arg, " ") > 0 Then arg = """" & arg & """"
        If i > 0 Then cmd = cmd & " "
        cmd = cmd & arg
    Next
    sh.Run cmd, 1, False
End If
