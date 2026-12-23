# The two PowerShell steps of chapter 9's signing jobs, with real programs, real signatures and Windows' own answers.
# PowerShell 7, as administrator, on a machine that you are going to throw away: it installs a test root for a few minutes.
$ErrorActionPreference = 'Stop'
$here, $us = $PSScriptRoot, 'CN=Larkspur Software, O=Larkspur Software, C=US'
$signtool = (Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\10.*\x64\signtool.exe" | Sort-Object FullName | Select-Object -Last 1).FullName
$lab = Join-Path $env:RUNNER_TEMP 'signing'; New-Item -ItemType Directory -Force $lab | Out-Null; Set-Location $lab
"$([Environment]::OSVersion.VersionString), PowerShell $($PSVersionTable.PSVersion), signtool $((Get-Item $signtool).VersionInfo.ProductVersion)"

# ---- a program, a library, and a library that another maker has signed
'static class P { static void Main() { System.Console.WriteLine("larkspur 2.4.1"); } }' | Set-Content app.cs
'public static class L { }' | Set-Content lib.cs
$csc = Get-ChildItem "$env:WINDIR\Microsoft.NET\Framework*\v4.0.30319\csc.exe" | Select-Object -Last 1
& $csc /nologo /out:app.exe app.cs; & $csc /nologo /target:library /out:lib.dll lib.cs
$python = python -c "import sys; print(sys.base_prefix)"
$theirs = (Get-ChildItem "$python\DLLs\*.pyd" | Where-Object { (Get-AuthenticodeSignature $_).Status -eq 'Valid' } | Select-Object -First 1).FullName
"the library by another maker: $(Split-Path -Leaf $theirs), signed by $((Get-AuthenticodeSignature $theirs).SignerCertificate.Subject)"

# ---- certificates: a root of our own, and what it vouches for
$root = New-SelfSignedCertificate -Type Custom -Subject 'CN=Larkspur Test Root (made up)' -KeyUsage CertSign, CRLSign, DigitalSignature `
  -CertStoreLocation Cert:\CurrentUser\My -NotAfter (Get-Date).AddDays(1) -TextExtension '2.5.29.19={critical}{text}ca=true&pathlength=0'
function New-Certificate($subject) {
  (New-SelfSignedCertificate -Type Custom -Subject $subject -Signer $root -KeyUsage DigitalSignature -CertStoreLocation Cert:\CurrentUser\My `
    -NotBefore (Get-Date).AddMinutes(-5) -NotAfter (Get-Date).AddHours(20) -TextExtension '2.5.29.37={text}1.3.6.1.5.5.7.3.3').Thumbprint
}
$ours, $other = (New-Certificate $us), (New-Certificate 'CN=Someone Else, O=Someone Else, C=US')
function Sign($file, $by = $ours, [switch]$noStamp) {
  $options = @('sign', '/q', '/fd', 'sha256', '/sha1', $by)
  if (-not $noStamp) { $options += '/tr', 'http://timestamp.acs.microsoft.com', '/td', 'sha256' }
  & $signtool @options $file; if ($LASTEXITCODE) { throw "signtool: exit code $LASTEXITCODE" }
}
function Damage($file) { $b = [IO.File]::ReadAllBytes($file); $b[1024] = $b[1024] -bxor 1; [IO.File]::WriteAllBytes($file, $b) }

"`n## A signed file, on a machine that doesn't know the root"
Copy-Item app.exe unknown.exe; Sign $lab\unknown.exe
$s = Get-AuthenticodeSignature unknown.exe
"$($s.Status): $($s.StatusMessage -replace '\s+', ' ')"
Export-Certificate -Cert $root -FilePath root.cer | Out-Null
Import-Certificate -FilePath root.cer -CertStoreLocation Cert:\LocalMachine\Root | Out-Null
"with the root installed: $((Get-AuthenticodeSignature unknown.exe).Status)"

# ---- each case: what lies in dist, and what the signing service does with each file on the list
$service = { param($file) Sign $file }
$app = @{ 'app.exe' = 'app.exe' }
$cases = [ordered]@{
  'signed by us, with a timestamp'  = $app, $service
  'signed by somebody else'         = $app, { param($file) Sign $file -by $other }
  'not signed'                      = $app, { }
  'changed after signing'           = $app, { param($file) Sign $file; Damage $file }
  'signed by us, no timestamp'      = $app, { param($file) Sign $file -noStamp }
  'publisher setting missing'       = $app, $service
  'no program in the folder'        = @{ 'notes.txt' = 'app.cs' }, $service
  'second of two files not signed'  = @{ 'app.exe' = 'app.exe'; 'lib\ours.dll' = 'lib.dll' }, { param($file) if ($file -like '*.exe') { Sign $file } }
  'library with its maker''s name'  = @{ 'app.exe' = 'app.exe'; 'lib\theirs.pyd' = $theirs }, $service
  'library damaged on the way'      = @{ 'app.exe' = 'app.exe'; 'lib\theirs.pyd' = $theirs }, $service
  'lib[1].dll beside lib1.dll'      = @{ 'app.exe' = 'app.exe'; 'lib1.dll' = $theirs; 'lib[1].dll' = 'lib.dll' }, $service
  'the same, and nobody signs it'   = @{ 'app.exe' = 'app.exe'; 'lib1.dll' = $theirs; 'lib[1].dll' = 'lib.dll' }, { param($file) if ($file -like '*.exe') { Sign $file } }
}
foreach ($version in 'first', 'now') {
  "`n## The two steps, $(if ($version -eq 'now') { 'as they are now' } else { 'as they were first' })"
  foreach ($name in $cases.Keys) {
    $content, $signs = $cases[$name]
    $dir = Join-Path $lab ([guid]::NewGuid()); New-Item -ItemType Directory "$dir\dist" | Out-Null
    foreach ($file in $content.Keys) {
      New-Item -ItemType Directory -Force (Split-Path "$dir\dist\$file") | Out-Null
      [IO.File]::Copy($(if ([IO.Path]::IsPathRooted($content[$file])) { $content[$file] } else { "$lab\$($content[$file])" }), "$dir\dist\$file")
    }
    if ($name -like 'library damaged*') { Damage "$dir\dist\lib\theirs.pyd" }
    $env:PUBLISHER = if ($name -like 'publisher setting*') { '' } else { $us }
    Push-Location $dir
    try {
      & "$here\signing_check\$version\list.ps1"
      $listed = @(Get-Content ours.txt)
      foreach ($file in $listed) { & $signs ([IO.Path]::GetFullPath($file, $dir)) }
      & "$here\signing_check\$version\check.ps1"
      $result = 'accepted'
    } catch { $result = "refused: $($_.Exception.Message)" }
    '{0,-34} {1,-34} on the list: {2}' -f $name, $result, (($listed | ForEach-Object { $_.Replace('.\dist\', '') }) -join ', ')
    if ($name -like 'lib?1?.dll beside*') {
      foreach ($file in [IO.Directory]::GetFiles("$dir\dist")) { "      $(Split-Path -Leaf $file): $((Get-AuthenticodeSignature -LiteralPath $file).Status)" }
      Get-Content signatures.txt | ForEach-Object { "      $($_.Substring(0, 12))...$($_.Substring(64))" }
    }
    Pop-Location
  }
}

"`n## A file that only Windows' own catalog vouches for"
$system = Get-ChildItem C:\Windows\System32\*.exe | Where-Object {
  $s = Get-AuthenticodeSignature $_; $s.Status -eq 'Valid' -and $s.SignatureType -eq 'Catalog' } | Select-Object -First 40
foreach ($file in $system) {                                       # the first that carries no signature of its own
  & $signtool verify /pa /q $file.FullName 2>&1 | Out-Null
  if ($LASTEXITCODE) {
    Copy-Item $file.FullName copy.exe; $s = Get-AuthenticodeSignature copy.exe
    "a copy of $($file.Name): Get-AuthenticodeSignature says $($s.Status), type $($s.SignatureType); signtool, which looks inside the file, finds no signature (exit code $LASTEXITCODE)"
    break
  }
}
Get-ChildItem Cert:\LocalMachine\Root | Where-Object Subject -like '*Larkspur Test Root*' | Remove-Item
exit 0
