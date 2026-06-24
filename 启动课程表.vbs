Set ws = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
ws.CurrentDirectory = fso.GetParentFolderName(WScript.ScriptFullName)

' 优先用 pythonw（无窗口），找不到就用 python
python = "pythonw"
If ws.ExpandEnvironmentStrings("%PATH%") <> "" Then
    On Error Resume Next
    ws.Exec "pythonw --version"
    If Err.Number <> 0 Then python = "python"
    On Error GoTo 0
End If

ws.Run python & " main.py", 0, False
