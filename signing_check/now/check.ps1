$ErrorActionPreference = 'stop'
$ours = @(Get-Content ours.txt)
if ($ours.Count -eq 0) { throw "nothing to check" }
$programs = Get-ChildItem dist -Recurse -File |
  Where-Object Extension -in .exe, .dll, .pyd
foreach ($file in $programs) {
  $s = Get-AuthenticodeSignature -LiteralPath $file.FullName
  if ($s.Status -ne "Valid") { throw "not validly signed" }
  if ((Resolve-Path -Relative -LiteralPath $file.FullName) -in $ours) {
    if ($s.SignerCertificate.Subject -cne $env:PUBLISHER) { throw "wrong signer" }
    if (-not $s.TimeStamperCertificate) { throw "no timestamp" }
  }
  $hash = (Get-FileHash -LiteralPath $file.FullName).Hash.ToLower()
  "$hash  $($file.Name)  $($s.SignerCertificate.Subject)" >> signatures.txt
}
