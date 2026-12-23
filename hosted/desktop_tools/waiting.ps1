# What a PowerShell script gets back from an installer that is a program with windows:   ./waiting.ps1 good-setup.exe bad-setup.exe '/S'
param([string]$Good, [string]$Bad, [string]$Switches)
$ErrorActionPreference = 'Continue'                                  # GitHub's wrapper sets "stop"
"PowerShell $($PSVersionTable.PSVersion), switches $Switches"
$program = "$env:ProgramFiles\Larkspur\larkspur.exe"
$words = $Switches -split ' '

function Try-It($label, [scriptblock]$command) {
  Get-Process | Where-Object Path -like '*larkspur*' | Wait-Process -Timeout 60 -ErrorAction SilentlyContinue
  Remove-Item "$env:ProgramFiles\Larkspur" -Recurse -Force -ErrorAction SilentlyContinue
  $global:LASTEXITCODE = $null
  $clock = [Diagnostics.Stopwatch]::StartNew()
  $answer = & $command
  '{0,-40} after {1,5:n1} s: LASTEXITCODE "{2}", answer "{3}", program there: {4}' -f $label, $clock.Elapsed.TotalSeconds, $LASTEXITCODE, "$answer", (Test-Path $program)
  Start-Sleep 5
}

Try-It 'as typed at a prompt' { & $Good $words }
"   five seconds later the program is there: $(Test-Path $program)"
Try-It 'as typed, one that fails' { & $Bad $words }
Try-It 'piped into Out-Null' { & $Good $words | Out-Null }
Try-It 'piped into Out-Null, one that fails' { & $Bad $words | Out-Null }
Try-It 'Start-Process -Wait -PassThru' { (Start-Process $Good $words -Wait -PassThru).ExitCode }
Try-It 'the same, one that fails' { (Start-Process $Bad $words -Wait -PassThru).ExitCode }
Try-It 'cmd /c, one that fails' { cmd /c "`"$Bad`" $Switches" }
exit 0                                                               # the last installer failed on purpose
