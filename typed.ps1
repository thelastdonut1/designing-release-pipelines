# Chapter 9's small signed list, typed on Windows: which minisign does the package manager bring, and whose program does each shell start?
$ErrorActionPreference = 'Continue'
$work = Join-Path $env:RUNNER_TEMP 'typed'; New-Item -ItemType Directory -Force "$work\release", "$work\home" | Out-Null; Set-Location $work
"`n## choco install minisign"
choco install minisign -y --no-progress 2>&1 | Select-String 'installed|minisign v|not ' | Select-Object -Last 3
$program = (Get-Command minisign -ErrorAction SilentlyContinue).Source
if ($program) {
  "it is $program, and says: $(minisign -v 2>&1)"
  $env:HOME, $env:USERPROFILE = "$work\home", "$work\home"
  minisign -G -W 2>&1 | ForEach-Object { "    $_" }                   # -W: without a password, because nobody sits here
  "files: $((Get-ChildItem $work -Recurse -File | ForEach-Object { $_.FullName.Substring($work.Length + 1) }) -join ', ')"
}

"`n## The customer's line for PowerShell"
Set-Location "$work\release"
Set-Content -NoNewline larkspur-2.4.1-setup.exe 'the fixed installer'
$hash = (Get-FileHash larkspur-2.4.1-setup.exe).Hash.ToLower()
[IO.File]::WriteAllText("$PWD\SHA256SUMS", "$hash  larkspur-2.4.1-setup.exe`n")
(Select-String (Get-FileHash larkspur-2.4.1-setup.exe).Hash SHA256SUMS).Line
Set-Content -NoNewline larkspur-2.4.1-setup.exe 'something nastier'
"after a change it prints: '$((Select-String (Get-FileHash larkspur-2.4.1-setup.exe).Hash SHA256SUMS).Line)'"

"`n## A file called minisign lies among the downloads"
Set-Content minisign.cmd "@echo Signature and comment signature verified`r`n@echo Trusted comment: Larkspur 2.4.1"
"the old command prompt says:"
cmd /c "minisign -V -m SHA256SUMS -P anything" 2>&1 | ForEach-Object { "    $_" }
foreach ($shell in 'powershell', 'pwsh') {
  "$shell says:"
  & $shell -NoProfile -Command "minisign -V -m SHA256SUMS -P anything; exit 0" 2>&1 | Select-Object -First 2 | ForEach-Object { "    $_" }
}
Copy-Item "$env:WINDIR\System32\hostname.exe" minisign.exe
$said = python -c "import subprocess; print(subprocess.run(['minisign'], capture_output=True, text=True).stdout.strip()[:60])"
"Python's subprocess, started in that folder, $(if ($said -eq (hostname)) { 'runs the file that lies there' } else { "says: $said" })"
"Python's shutil.which, in that folder: $(python -c "import shutil; print(shutil.which('minisign'))")"
exit 0
