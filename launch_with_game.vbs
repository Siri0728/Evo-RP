' Silent Steam Launcher for EVO-RP (zero .cmd console window!)
' Automatically launches compiled EVO-RP.exe if present, otherwise runs from Python source.
Option Explicit
Dim sh, fso, dir, origDir, exePath, parentExePath, pywPath, i, cmd, arg, gameExe, logPath, lf
Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
dir = fso.GetParentFolderName(WScript.ScriptFullName)
origDir = sh.CurrentDirectory
exePath = dir & "\EVO-RP.exe"
parentExePath = fso.GetParentFolderName(dir) & "\EVO-RP.exe"
pywPath = dir & "\eifel_career_overlay.pyw"

' Lightweight diagnostic log in %LOCALAPPDATA%\EVO-RP\steam_launch.log
logPath = sh.ExpandEnvironmentStrings("%LOCALAPPDATA%") & "\EVO-RP\steam_launch.log"
Sub WriteLog(msg)
    On Error Resume Next
    If fso.FolderExists(fso.GetParentFolderName(logPath)) Then
        Set lf = fso.OpenTextFile(logPath, 8, True)
        lf.WriteLine Now & " | " & msg
        lf.Close
    End If
End Sub

WriteLog "ARGS(" & WScript.Arguments.Count & ") origDir=" & origDir
For i = 0 To WScript.Arguments.Count - 1
    WriteLog "  arg[" & i & "]=" & WScript.Arguments(i)
Next

' 1. Launch EVO-RP completely silently (window style 0 = hidden)
sh.CurrentDirectory = dir
If fso.FileExists(exePath) Then
    WriteLog "LAUNCH_APP exe=" & exePath
    sh.Run """" & exePath & """", 0, False
ElseIf fso.FileExists(parentExePath) Then
    sh.CurrentDirectory = fso.GetParentFolderName(dir)
    WriteLog "LAUNCH_APP parentExe=" & parentExePath
    sh.Run """" & parentExePath & """", 0, False
ElseIf fso.FileExists(pywPath) Then
    WriteLog "LAUNCH_APP pyw=" & pywPath
    sh.Run "pythonw.exe """ & pywPath & """", 0, False
End If

' 2. Launch Assetto Corsa EVO (%command% passed by Steam) from the GAME's own folder
If WScript.Arguments.Count > 0 Then
    gameExe = WScript.Arguments(0)
    If fso.FileExists(gameExe) Then
        sh.CurrentDirectory = fso.GetParentFolderName(gameExe)
    Else
        sh.CurrentDirectory = origDir
    End If
    cmd = ""
    For i = 0 To WScript.Arguments.Count - 1
        arg = WScript.Arguments(i)
        If Left(arg, 1) <> """" And InStr(arg, " ") > 0 Then
            arg = """" & arg & """"
        End If
        If i > 0 Then cmd = cmd & " "
        cmd = cmd & arg
    Next
    WriteLog "LAUNCH_GAME cwd=" & sh.CurrentDirectory & " cmd=" & cmd
    If Trim(Replace(cmd, """", "")) <> "" And LCase(Trim(cmd)) <> "%command%" Then
        ' WaitOnReturn=True so Steam keeps tracking the running game, playtime & overlay
        sh.Run cmd, 1, True
    Else
        WriteLog "SKIP_GAME invalid/unexpanded cmd=" & cmd
    End If
End If
