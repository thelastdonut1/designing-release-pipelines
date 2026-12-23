# Chapter 9's small signed list, typed on Windows: which minisign do the package managers bring, do the versions understand each other,
# and whose program does each shell start?
$ErrorActionPreference = 'Continue'
$work = Join-Path $env:RUNNER_TEMP 'typed'; New-Item -ItemType Directory -Force "$work\release", "$work\home" | Out-Null; Set-Location $work
"`n## choco install minisign"
choco install minisign -y --no-progress 2>&1 | Select-String 'installed|minisign v|not ' | Select-Object -Last 3
$program = (Get-Command minisign -ErrorAction SilentlyContinue).Source
"it is $program, and says: $(minisign -v 2>&1)"
$old = (Get-ChildItem C:\ProgramData\chocolatey\lib\minisign -Recurse -Filter minisign.exe | Select-Object -First 1).FullName

"`n## The version that Scoop installs, with the address and the hash from its recipe of today"
Invoke-WebRequest https://github.com/jedisct1/minisign/releases/download/2.0.1/minisign-2.0.1-win64.zip -OutFile new.zip
if ((Get-FileHash new.zip).Hash -ne 'c96dba875b7b8ad9c0e5f1341182ee1854f03f8b0315dfd7faa39a9770297bf9') { 'WRONG HASH'; exit 1 }
Expand-Archive new.zip new
$new = (Get-ChildItem new -Recurse -Filter minisign.exe | Where-Object FullName -like '*x86_64*').FullName
"it says: $(& $new -v 2>&1)"

"`n## Does the old one understand the new one?"
$env:MINISIGN_CONFIG_DIR = "$work\home"
$env:HOME, $env:USERPROFILE = "$work\home", "$work\home"
foreach ($kind in @('-G', '-W'), @('-G', '-E', '-W')) {              # -W: without a password, because nobody sits here
  $dir = New-Item -ItemType Directory "$work\$($kind -join '')"; Push-Location $dir
  Remove-Item "$work\home\*" -Recurse -ErrorAction SilentlyContinue
  & $new @kind 2>&1 | Out-Null
  [IO.File]::WriteAllText("$dir\SHA256SUMS", "made up`n")
  & $new -S -m SHA256SUMS -t 'Larkspur 2.4.1' $(if ('-E' -in $kind) { '-E' }) 2>&1 | Out-Null
  $files = Get-ChildItem $dir, "$work\home" -Recurse -File | Where-Object Name -ne SHA256SUMS | ForEach-Object { $_.Name }
  "minisign $($kind -join ' ') makes: $($files -join ', ')"
  $key = (Get-Content (Get-ChildItem *.pub | Select-Object -First 1))[-1]
  foreach ($program in $new, $old) {
    $said = @(& $program -V -m SHA256SUMS -P $key 2>&1 | ForEach-Object { "$_" } | Where-Object { $_ }); $code = $LASTEXITCODE
    "    checked by $(& $program -v 2>&1): exit code $code, $($said[0])"
  }
  Pop-Location
}

"`n## The customer's line for PowerShell"
Set-Location "$work\release"
[IO.File]::WriteAllText("$PWD\larkspur-2.4.1-setup.exe", 'the fixed installer')
$hash = (Get-FileHash larkspur-2.4.1-setup.exe).Hash.ToLower()
[IO.File]::WriteAllText("$PWD\SHA256SUMS", "$hash  larkspur-2.4.1-setup.exe`n")
(Select-String (Get-FileHash larkspur-2.4.1-setup.exe).Hash SHA256SUMS).Line
[IO.File]::WriteAllText("$PWD\larkspur-2.4.1-setup.exe", 'something nastier')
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
"signed_list.py, started in that folder:"
python "$env:GITHUB_WORKSPACE\ch09\signed_list.py" 2>&1 | Select-Object -Last 1 | ForEach-Object { "    $_" }
"the same, with the path of the real program:"
python "$env:GITHUB_WORKSPACE\ch09\signed_list.py" (Resolve-Path "$work\new" | Get-ChildItem -Recurse -Filter minisign.exe | Where-Object FullName -like '*x86_64*').FullName 2>&1 | Select-Object -Last 6 | ForEach-Object { "    $_" }
exit 0
