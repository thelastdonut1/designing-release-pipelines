# A real program whose certificate lasted three days: what does Windows say about its signature later on?
$ErrorActionPreference = 'Continue'
$signtool = (Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\10.*\x64\signtool.exe" | Sort-Object FullName | Select-Object -Last 1).FullName
Set-Location (New-Item -ItemType Directory -Force C:\larkspur-lab\download)
curl.exe -sSLO https://github.com/cli/cli/releases/download/v2.108.0/gh_2.108.0_windows_amd64.zip
Expand-Archive gh_2.108.0_windows_amd64.zip . -Force
$file = (Get-ChildItem . -Recurse -Filter gh.exe).FullName
$s = Get-AuthenticodeSignature $file
"SHA-256 $((Get-FileHash $file).Hash.Substring(0, 16).ToLower())"
"now $((Get-Date).ToUniversalTime().ToString('u')); certificate $($s.SignerCertificate.NotBefore.ToUniversalTime().ToString('u')) to $($s.SignerCertificate.NotAfter.ToUniversalTime().ToString('u'))"
"Get-AuthenticodeSignature: $($s.Status), signed by $($s.SignerCertificate.Subject)"
$said = & $signtool verify /pa /v $file 2>&1 | Out-String
"signtool verify /pa: $LASTEXITCODE"; $said -split "`r?`n" | Where-Object { $_ -match 'timestamped|Successfully' } | ForEach-Object { "   $($_.Trim())" }
