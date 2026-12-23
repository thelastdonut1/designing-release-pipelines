# Does a PowerShell script see msiexec's exit code? Run it with an .msi that installs and one that fails:
#   pwsh -File from_powershell.ps1 good.msi broken.msi
param([string]$Good, [string]$Broken)
$ErrorActionPreference = 'Continue'                                  # GitHub's wrapper sets "stop"
"PowerShell $($PSVersionTable.PSVersion)"
$program = "$env:ProgramFiles\Larkspur\larkspur.exe"

function Settle { while (Get-Process msiexec -ErrorAction SilentlyContinue | Where-Object SessionId -ne 0) { Start-Sleep -Milliseconds 300 } }

function Try-It($label, [scriptblock]$command) {
  $global:LASTEXITCODE = $null
  $clock = [Diagnostics.Stopwatch]::StartNew()
  $answer = & $command
  '{0,-46} after {1,6:n1} s: LASTEXITCODE "{2}", answer "{3}", program installed: {4}' -f $label, $clock.Elapsed.TotalSeconds, $LASTEXITCODE, "$answer", (Test-Path $program)
  Settle
}

function Remove-It { Start-Process msiexec "/x `"$Good`" /quiet /norestart" -Wait }

Try-It 'as typed at a prompt' { msiexec /package $Good /quiet /norestart /log install.log }
"   later: program installed: $(Test-Path $program); beginning of the log: $((Get-Content install.log -TotalCount 1).Trim())"
Remove-It
Try-It 'as typed, a package that fails' { msiexec /package $Broken /quiet /norestart /log install.log }
Try-It 'piped into Out-Null' { msiexec /package $Good /quiet /norestart | Out-Null }
Remove-It
Try-It 'Start-Process -Wait -PassThru' { (Start-Process msiexec "/package `"$Good`" /quiet /norestart" -Wait -PassThru).ExitCode }
Remove-It
Try-It 'Start-Process, a package that fails' { (Start-Process msiexec "/package `"$Broken`" /quiet /norestart" -Wait -PassThru).ExitCode }
Try-It 'through cmd /c' { cmd /c "msiexec /package `"$Good`" /quiet /norestart" }
Remove-It
