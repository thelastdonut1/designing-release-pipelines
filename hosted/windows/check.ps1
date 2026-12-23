$ErrorActionPreference = 'stop'
$files = @(Get-ChildItem dist -Filter *.exe)
if ($files.Count -eq 0) { throw "nothing to check" }
foreach ($file in $files) {
  $s = Get-AuthenticodeSignature $file.FullName
  if ($s.Status -ne "Valid") { throw "not validly signed" }
  if ($s.SignerCertificate.Subject -cne $env:PUBLISHER) { throw "wrong signer" }
  if (-not $s.TimeStamperCertificate) { throw "no timestamp" }
}

