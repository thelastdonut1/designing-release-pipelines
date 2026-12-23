# Check a winget manifest for a made-up package on this machine, and install from it. Nothing is sent to any catalogue.
#   powershell -File winget.ps1 larkspur-2.4.1.msi other.msi          (the second stands for a file that was exchanged later)
param([string]$Package, [string]$Exchanged, [string]$ProductCode, [string]$UpgradeCode)
$ErrorActionPreference = 'Continue'                                  # GitHub's wrapper sets "stop"
$winget = (Get-Command winget -ErrorAction SilentlyContinue).Source
"winget on the PATH: $(if ($winget) { $winget } else { 'no' })"
if (-not $winget) {
  Add-AppxPackage -RegisterByFamilyName -MainPackage Microsoft.DesktopAppInstaller_8wekyb3d8bbwe -ErrorAction SilentlyContinue
  $winget = (Get-ChildItem "$env:ProgramFiles\WindowsApps\Microsoft.DesktopAppInstaller_*_8wekyb3d8bbwe\winget.exe" -ErrorAction SilentlyContinue | Select-Object -Last 1).FullName
}
if (-not $winget) { 'winget is not on this machine'; exit 0 }
function Ask-WinGet { $said = & $winget @args --disable-interactivity 2>&1 | Out-String; $code = $LASTEXITCODE
  ($said -split "`r?`n" | ForEach-Object { $_.Trim() } | Where-Object { $_.Length -gt 3 -and $_ -notmatch '[\u2588\u2592]' } | Select-Object -Last 6 | ForEach-Object { "    $_" })
  '    exit code {0} (0x{0:X8})' -f $code }
"winget $(& $winget --version)"

$site = 'C:\larkspur-lab\winget\site'; $manifest = 'C:\larkspur-lab\winget\manifest'
New-Item -ItemType Directory -Force $site, $manifest | Out-Null
Copy-Item $Package "$site\larkspur-2.4.1.msi"
$common = "PackageIdentifier: Larkspur.Larkspur`nPackageVersion: 2.4.1`n"
$schema = '# yaml-language-server: $schema=https://aka.ms/winget-manifest.{0}.1.9.0.schema.json' + "`n"
function Write-Manifest($hash, $license = "License: Not for sale`n") {
  Set-Content "$manifest\Larkspur.Larkspur.yaml" "$($schema -f 'version')${common}DefaultLocale: en-US`nManifestType: version`nManifestVersion: 1.9.0"
  Set-Content "$manifest\Larkspur.Larkspur.locale.en-US.yaml" "$($schema -f 'defaultLocale')${common}PackageLocale: en-US`nPublisher: Nobody`nPackageName: Larkspur`n${license}ShortDescription: A made-up program.`nManifestType: defaultLocale`nManifestVersion: 1.9.0"
  Set-Content "$manifest\Larkspur.Larkspur.installer.yaml" @"
$($schema -f 'installer')${common}InstallerType: msi
Scope: machine
Installers:
- Architecture: x64
  InstallerUrl: http://127.0.0.1:8765/larkspur-2.4.1.msi
  InstallerSha256: $hash
  ProductCode: '$ProductCode'
  AppsAndFeaturesEntries:
  - ProductCode: '$ProductCode'
    UpgradeCode: '$UpgradeCode'
ManifestType: installer
ManifestVersion: 1.9.0
"@
}
$hash = (Get-FileHash "$site\larkspur-2.4.1.msi").Hash
Write-Manifest $hash
'validate a complete manifest'; Ask-WinGet validate --manifest $manifest
Get-ChildItem $manifest | ForEach-Object { Set-Content $_.FullName (Get-Content $_.FullName | Select-Object -Skip 1) }
'validate, without the first line that names the schema'; Ask-WinGet validate --manifest $manifest
Write-Manifest $hash.Substring(1)
'validate, one digit of the hash missing'; Ask-WinGet validate --manifest $manifest
Write-Manifest $hash ''
'validate, no licence named'; Ask-WinGet validate --manifest $manifest

Write-Manifest $hash
$server = Start-Process python "-m http.server 8765 --bind 127.0.0.1 --directory $site" -PassThru -WindowStyle Hidden
Start-Sleep 2
Ask-WinGet settings --enable LocalManifestFiles
'install from the manifest'; Ask-WinGet install --manifest $manifest --silent --accept-package-agreements --accept-source-agreements
"    the program says: $(& "$env:ProgramFiles\Larkspur\larkspur.exe")"
Start-Process msiexec "/x $ProductCode /quiet /norestart" -Wait
Copy-Item $Exchanged "$site\larkspur-2.4.1.msi" -Force
'the file behind the address was exchanged'; Ask-WinGet install --manifest $manifest --silent --accept-package-agreements --accept-source-agreements
"    installed: $(Test-Path "$env:ProgramFiles\Larkspur\larkspur.exe")"
Stop-Process $server
exit 0                                                               # not winget's last answer
