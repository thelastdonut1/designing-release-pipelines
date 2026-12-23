# Inno Setup's SignedUninstaller, step by step. Run after signing.ps1 in the same session, or alone: it makes a certificate of its own.
$ErrorActionPreference = 'Continue'
$signtool = (Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\10.*\x64\signtool.exe" | Sort-Object FullName | Select-Object -Last 1).FullName
$work = Join-Path $env:RUNNER_TEMP 'inno'; New-Item -ItemType Directory -Force "$work\dist" | Out-Null; Set-Location $work
if (-not (Get-Command iscc -ErrorAction SilentlyContinue)) { 'no Inno Setup on this machine'; exit 0 }
Copy-Item "$env:RUNNER_TEMP\signing\app.exe" dist\larkspur.exe
$script = "[Setup]`nAppName=Larkspur`nAppVersion=2.4.1`nDefaultDirName={autopf}\Larkspur`nOutputDir=.`nOutputBaseFilename=larkspur-2.4.1-setup`n" +
  "SignedUninstaller=yes`nSignedUninstallerDir=.`n[Files]`nSource: `"dist\*`"; DestDir: `"{app}`""
Set-Content larkspur.iss $script
$certificate = New-SelfSignedCertificate -Type CodeSigningCert -Subject 'CN=Larkspur Software, O=Larkspur Software, C=US' -CertStoreLocation Cert:\CurrentUser\My -NotAfter (Get-Date).AddDays(1)
Export-Certificate -Cert $certificate -FilePath own.cer | Out-Null
Import-Certificate -FilePath own.cer -CertStoreLocation Cert:\LocalMachine\Root | Out-Null
function Compile($what) {
  $said = iscc larkspur.iss 2>&1 | Out-String
  "$what`: exit code $LASTEXITCODE"
  ($said -split "`r?`n" | Where-Object { $_ -match 'uninst|error|signed|successful' } | Select-Object -Last 4) | ForEach-Object { "    $($_.Trim())" }
  "    beside the script: $((Get-ChildItem -File | Select-Object -ExpandProperty Name) -join ', ')"
}
Compile 'first time'
foreach ($file in Get-ChildItem uninst*.e*) {
  & $signtool sign /q /fd sha256 /sha1 $certificate.Thumbprint $file.FullName; "signing $($file.Name): exit code $LASTEXITCODE"
}
Compile 'after signing that file'
if (Test-Path larkspur-2.4.1-setup.exe) {
  Start-Process .\larkspur-2.4.1-setup.exe '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART' -Wait
  foreach ($file in Get-ChildItem "$env:ProgramFiles*\Larkspur\unins*.exe") {
    $s = Get-AuthenticodeSignature $file.FullName; "installed: $($file.Name) is $($s.Status), $($s.SignerCertificate.Subject)"
  }
}

# The line of the job `pack`, with Chapter 7's script and a program that has been signed.
Set-Location (New-Item -ItemType Directory -Force "$env:RUNNER_TEMP\pack"); New-Item -ItemType Directory -Force dist | Out-Null
Copy-Item "$env:GITHUB_WORKSPACE\ch07\larkspur.iss" .; Copy-Item "$env:RUNNER_TEMP\signing\app.exe" dist\larkspur.exe
& $signtool sign /q /fd sha256 /sha1 $certificate.Thumbprint dist\larkspur.exe
$env:VERSION = '2.4.1'
iscc /O. "/DVersion=$env:VERSION" /DBuilt=dist larkspur.iss | Select-Object -Last 2
"`npack: exit code $LASTEXITCODE, $((Get-ChildItem larkspur-*-setup.exe).Name)"
Start-Process ".\larkspur-$env:VERSION-setup.exe" '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART' -Wait
foreach ($file in Get-ChildItem "$env:ProgramFiles*\Larkspur" -Recurse -Filter *.exe) { "installed: $($file.FullName) is $((Get-AuthenticodeSignature $file.FullName).Status)" }

# The same script with a signed uninstaller, for two releases in a row. What makes Inno Setup ask for a new file?
$lines = Get-Content larkspur.iss
$add = 'SignedUninstaller=yes', 'SignedUninstallerDir=.'
foreach ($kind in 'as in Chapter 7', 'without VersionInfoVersion', 'with VersionInfoProductVersion=2') {
  $folder = New-Item -ItemType Directory -Force ($kind -replace '[ =]', '-'); Copy-Item dist $folder -Recurse; Push-Location $folder
  $extra = $add + $(if ($kind -like 'with *') { 'VersionInfoProductVersion=2' })
  $lines | Where-Object { $kind -ne 'without VersionInfoVersion' -or $_ -notmatch '^VersionInfoVersion' } |
    ForEach-Object { $_; if ($_ -eq '[Setup]') { $extra | Where-Object { $_ } } } | Set-Content larkspur.iss
  foreach ($version in '2.4.1', '2.4.1', '2.5.0') {
    iscc /Q /O. "/DVersion=$version" /DBuilt=dist larkspur.iss 2>&1 | Out-Null
    "$kind, $version`: exit code $LASTEXITCODE, uninstallers here: $((Get-ChildItem uninst-*).Count)"
    foreach ($file in Get-ChildItem uninst-* | Where-Object { (Get-AuthenticodeSignature $_.FullName).Status -ne 'Valid' }) {
      & $signtool sign /q /fd sha256 /sha1 $certificate.Thumbprint $file.FullName
    }
  }
  if (Test-Path larkspur-2.5.0-setup.exe) {
    $info = (Get-Item larkspur-2.5.0-setup.exe).VersionInfo; "    the installer says: file version $($info.FileVersion.Trim()), product version $($info.ProductVersion.Trim())"
    Start-Process .\larkspur-2.5.0-setup.exe '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART' -Wait
    foreach ($file in Get-ChildItem "$env:ProgramFiles\Larkspur" -Recurse -Filter *.exe) { "    installed: $($file.FullName) is $((Get-AuthenticodeSignature $file.FullName).Status)" }
    $entry = Get-ItemProperty 'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Larkspur-7C1E_is1'; "    in the list of programs: $($entry.DisplayName), $($entry.DisplayVersion)"
  }
  Pop-Location
}
Get-ChildItem Cert:\LocalMachine\Root | Where-Object Thumbprint -eq $certificate.Thumbprint | Remove-Item
exit 0
