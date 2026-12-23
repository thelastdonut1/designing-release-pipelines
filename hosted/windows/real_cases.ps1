# The eight cases of cases.ps1 with real files, real signatures and the real Get-AuthenticodeSignature.
# Run signing.ps1 first: it makes the certificates, installs the test root and signs the files used here.
#   pwsh -File real_cases.ps1 path\to\check.ps1
param([string]$Check)
$store = 'C:\larkspur-lab\signing'                                 # check.ps1 uses the name $files itself
$right = 'CN=Larkspur Software, O=Larkspur Software, C=US'
$changed = [IO.File]::ReadAllBytes("$store\stamped.exe"); $changed[1024] = $changed[1024] -bxor 1
[IO.File]::WriteAllBytes("$store\changed.exe", $changed)
$cases = [ordered]@{
  'signed by us, with a timestamp' = 'accepted', $right, 'stamped.exe'
  'signed by somebody else'        = 'refused: wrong signer', $right, 'other.exe'
  'not signed'                     = 'refused: not validly signed', $right, 'unsigned.exe'
  'changed after signing'          = 'refused: not validly signed', $right, 'changed.exe'
  'signed by us, no timestamp'     = 'refused: no timestamp', $right, 'signed.exe'
  'publisher setting missing'      = 'refused: wrong signer', '', 'stamped.exe'
  'no program in the folder'       = 'refused: nothing to check', $right
  'second of two files not signed' = 'refused: not validly signed', $right, 'stamped.exe', 'unsigned.exe'
}
"PowerShell $($PSVersionTable.PSVersion)"
foreach ($name in $cases.Keys) {
  $expected, $env:PUBLISHER, $wanted = $cases[$name]
  $dir = Join-Path ([IO.Path]::GetTempPath()) "sig-$([guid]::NewGuid())"
  New-Item -ItemType Directory "$dir/dist" | Out-Null
  $n = 0; foreach ($file in $wanted) { $n++; Copy-Item "$store\$file" "$dir/dist/app$n.exe" }
  Push-Location $dir
  try { . $Check; $result = 'accepted' } catch { $result = "refused: $($_.Exception.Message)" }
  Pop-Location; Remove-Item -Recurse $dir
  '{0} {1,-34} {2}' -f $(if ($result -eq $expected) { 'as expected' } else { 'SURPRISE   ' }), $name, $result
}
