# Sign a made-up program with made-up certificates, and ask Windows what it thinks of the result.
# Windows PowerShell 5.1, as administrator, on a machine that you are going to throw away: it installs a test root.
$ErrorActionPreference = 'Continue'                                  # GitHub's wrapper sets "stop"
$signtool = (Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\10.*\x64\signtool.exe" | Sort-Object FullName | Select-Object -Last 1).FullName
$lab = 'C:\larkspur-lab\signing'
New-Item -ItemType Directory -Force $lab | Out-Null
Set-Location $lab
"PowerShell $($PSVersionTable.PSVersion); signtool $((Get-Item $signtool).VersionInfo.ProductVersion)"
Copy-Item 'C:\larkspur-lab\programs\2.4.1_2.4.1.0_0\larkspur.exe' unsigned.exe

# ---- certificates: a root of our own, and what it vouches for ----------------------------------------------------------
$root = New-SelfSignedCertificate -Type Custom -Subject 'CN=Larkspur Test Root (made up)' -KeyUsage CertSign, CRLSign, DigitalSignature `
  -CertStoreLocation Cert:\CurrentUser\My -NotAfter (Get-Date).AddDays(1) -TextExtension '2.5.29.19={critical}{text}ca=true&pathlength=0'
function New-Certificate($subject, $end, $purposes = '1.3.6.1.5.5.7.3.3') {
  (New-SelfSignedCertificate -Type Custom -Subject $subject -Signer $root -KeyUsage DigitalSignature -CertStoreLocation Cert:\CurrentUser\My `
    -NotBefore (Get-Date).AddMinutes(-5) -NotAfter $end -TextExtension "2.5.29.37={text}$purposes").Thumbprint
}
$us = New-Certificate 'CN=Larkspur Software, O=Larkspur Software, C=US' (Get-Date).AddHours(20)
$other = New-Certificate 'CN=Someone Else, O=Someone Else, C=US' (Get-Date).AddHours(20)

# ---- asking Windows ------------------------------------------------------------------------------------------------------
function Run-SignTool { $said = & $signtool @args 2>&1 | Out-String; $script:code = $LASTEXITCODE
  $script:why = ($said -split "`r?`n" | Where-Object { $_ -match 'SignTool (Error|Warning)' } | Select-Object -First 1) -replace '^.*?(SignTool (Error|Warning))', '$1' }
function Ask($label, $file, $expected) {
  $s = Get-AuthenticodeSignature $file
  Run-SignTool verify /pa $file
  $answer = "$($s.Status)/$code"
  '{0} {1,-46} {2,-13} signtool verify /pa: {3}{4}' -f $(if ($answer -eq $expected) { 'as expected' } elseif ($expected) { 'SURPRISE   ' } else { 'no forecast' }),
    $label, $s.Status, $code, $(if ($expected -and $answer -ne $expected) { "   expected $expected" })
  "              $($s.StatusMessage -replace '\s+', ' ')"
  if ($why) { "              $why" }
}
function Sign($name, $thumbprint, $stamp) {
  Copy-Item unsigned.exe $name
  $options = @('sign', '/fd', 'sha256', '/sha1', $thumbprint)
  if ($stamp) { $options += @('/tr', $stamp, '/td', 'sha256') }
  Run-SignTool @options $name
  if ($code) { "signing $name`: exit code $code, $why" }
}

"`n## The root isn't known, then it is"
Sign signed.exe $us
Ask 'not signed' "$lab\unsigned.exe" 'NotSigned/1'
Ask 'signed, the root is unknown' "$lab\signed.exe" 'UnknownError/1'
Export-Certificate -Cert $root -FilePath root.cer | Out-Null
Import-Certificate -FilePath root.cer -CertStoreLocation Cert:\LocalMachine\Root | Out-Null
Ask 'signed, the root is installed' "$lab\signed.exe" 'Valid/0'

"`n## Changing a signed file"
$bytes = [IO.File]::ReadAllBytes("$lab\signed.exe")
$header = [BitConverter]::ToInt32($bytes, 0x3C) + 24
$pointer = $header + $(if ([BitConverter]::ToUInt16($bytes, $header) -eq 0x20B) { 112 } else { 96 }) + 32
$block, $size = [BitConverter]::ToInt32($bytes, $pointer), [BitConverter]::ToInt32($bytes, $pointer + 4)
"file $($bytes.Length) bytes; signature block of $size bytes at $block"
function Save($name, [byte[]]$content) { [IO.File]::WriteAllBytes("$lab\$name", $content) }
$copy = $bytes.Clone(); $copy[1024] = $copy[1024] -bxor 1; Save 'byte.exe' $copy
Ask 'one byte of the program changed' "$lab\byte.exe" 'HashMismatch/1'
$copy = $bytes.Clone(); $copy[$header + 64] = $copy[$header + 64] -bxor 1; Save 'checksum.exe' $copy
Ask 'one byte of the checksum field changed' "$lab\checksum.exe" 'Valid/0'
Save 'appended.exe' ($bytes + [byte[]](1..8))
Ask 'eight bytes added behind the signature' "$lab\appended.exe" 'HashMismatch/1'
$copy = $bytes + [byte[]](1..8)                                   # the same bytes, but the block is said to be longer
[BitConverter]::GetBytes($size + 8).CopyTo($copy, $pointer + 4)
[BitConverter]::GetBytes([BitConverter]::ToInt32($bytes, $block) + 8).CopyTo($copy, $block)
Save 'inside.exe' $copy
Ask 'eight bytes added inside the signature block' "$lab\inside.exe" 'Valid/0'
$strict = 'HKLM:\Software\Microsoft\Cryptography\Wintrust\Config'
New-Item $strict -Force | Out-Null
foreach ($type in 'DWord', 'String') {
  New-ItemProperty $strict EnableCertPaddingCheck -Value 1 -PropertyType $type -Force | Out-Null
  $now = powershell -NoProfile -c "(Get-AuthenticodeSignature $lab\inside.exe).Status; (Get-AuthenticodeSignature $lab\signed.exe).Status"
  "   with EnableCertPaddingCheck = 1 ($type), in a new process: added bytes $($now[0]), untouched file $($now[1])"
}
Remove-Item $strict -Recurse
Copy-Item signed.exe stripped.exe
Run-SignTool remove /s stripped.exe
"signature removed with signtool (exit code $code): same bytes as before signing: $((Get-FileHash stripped.exe).Hash -eq (Get-FileHash unsigned.exe).Hash)"
$before = [IO.File]::ReadAllBytes("$lab\unsigned.exe"); $now = [IO.File]::ReadAllBytes("$lab\stripped.exe")
$places = 0..([Math]::Min($before.Length, $now.Length) - 1) | Where-Object { $before[$_] -ne $now[$_] }
"   lengths $($before.Length) and $($now.Length); different at $($places -join ', '); the checksum field is at $($header + 64)"
foreach ($name in 'unsigned.exe', 'signed.exe', 'stripped.exe') {
  '{0,-14} SHA-256 {1}  Windows'' own hash {2}' -f $name, (Get-FileHash $name).Hash.Substring(0, 16).ToLower(),
    (Get-AppLockerFileInformation -Path "$lab\$name").Hash.ToString().Replace('SHA256 0x', '').Substring(0, 16).ToLower()
}

"`n## Timestamps and expiry"
$servers = 'http://timestamp.acs.microsoft.com', 'http://timestamp.digicert.com'
$end = (Get-Date).AddMinutes(4)
$short = New-Certificate 'CN=Larkspur Software (four minutes), O=Larkspur Software, C=US' $end
$test = New-Certificate 'CN=Larkspur Software (test only), O=Larkspur Software, C=US' $end '1.3.6.1.5.5.7.3.3,1.3.6.1.4.1.311.10.3.13'
foreach ($server in $servers) {
  Sign stamped.exe $us $server
  $s = Get-AuthenticodeSignature stamped.exe
  "$server`: exit code $code, timestamp by $($s.TimeStamperCertificate.Subject)"
  if (-not $code -and $s.TimeStamperCertificate) { $good = $server }
}
Sign 'short plain.exe' $short
Sign 'short stamped.exe' $short $good
Sign 'test stamped.exe' $test $good
Ask 'four-minute certificate, no timestamp' "$lab\short plain.exe" 'Valid/0'
Ask 'four-minute certificate, timestamp' "$lab\short stamped.exe" 'Valid/0'
Ask 'the same with a test certificate' "$lab\test stamped.exe" 'Valid/0'
$web = Start-Process python '-m http.server 8124 --bind 127.0.0.1' -PassThru -WindowStyle Hidden      # a server, but not for timestamps
Start-Sleep 2
foreach ($try in @('/tr', 'http://127.0.0.1:9/', 'nobody there'), @('/t', 'http://127.0.0.1:9/', 'nobody there'), @('/tr', 'http://127.0.0.1:8124/', 'the wrong server')) {
  Copy-Item unsigned.exe nobody.exe
  $options = @('sign', '/fd', 'sha256', '/sha1', $us, $try[0], $try[1]); if ($try[0] -eq '/tr') { $options += @('/td', 'sha256') }
  Run-SignTool @options nobody.exe
  "signtool sign $($try[0]), $($try[2]): exit code $code (documented: 2, a warning), $why; the file is now: $((Get-AuthenticodeSignature nobody.exe).Status)"
}
Copy-Item signed.exe later.exe
Run-SignTool timestamp /tr 'http://127.0.0.1:9/' /td sha256 later.exe
"signtool timestamp on a signed file, nobody there: exit code $code, $why; the file is now: $((Get-AuthenticodeSignature later.exe).Status)"
Stop-Process $web
Run-SignTool verify /pa /tw signed.exe
"signtool verify /pa /tw without a timestamp: exit code $code (documented: 2): $why"
Run-SignTool verify /pa /tw stamped.exe
"signtool verify /pa /tw with a timestamp: exit code $code"
Sign other.exe $other $good

$wait = [int]($end - (Get-Date)).TotalSeconds + 15
if ($wait -gt 0) { "waiting $wait s for the end of the four minutes"; Start-Sleep $wait }
Ask 'expired, no timestamp' "$lab\short plain.exe" 'UnknownError/1'
Ask 'expired, timestamp' "$lab\short stamped.exe" 'Valid/0'
Ask 'expired, timestamp, test certificate' "$lab\test stamped.exe" 'UnknownError/1'
exit 0                                                               # not the last answer of signtool
