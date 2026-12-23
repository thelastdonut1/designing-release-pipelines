# Runs a command as the system account through Windows' scheduler, and removes the task again.
$install = "cmd /c whoami > C:\try-larkspur.txt"
schtasks /create /tn try-larkspur /ru SYSTEM /sc once /st 23:59 /tr $install
schtasks /run /tn try-larkspur
Start-Sleep 5
schtasks /query /tn try-larkspur /v /fo list | Select-String 'Status|Last Result'
"it ran as: $(Get-Content C:\try-larkspur.txt)"
"--- deleting"
schtasks /delete /tn try-larkspur /f
"exit code $LASTEXITCODE"
"--- is it gone?"
schtasks /query /tn try-larkspur
"exit code $LASTEXITCODE"
exit 0
