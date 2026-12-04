' Starts Nova PC without a console window.
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
root = fso.GetParentFolderName(fso.GetParentFolderName(WScript.ScriptFullName))
sh.CurrentDirectory = root
On Error Resume Next
sh.Run "pythonw -m nova", 0, False
If Err.Number <> 0 Then
  sh.Run "python -m nova", 1, False
End If
