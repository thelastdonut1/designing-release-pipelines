$ErrorActionPreference = 'stop'
$ours = Get-ChildItem dist -Recurse -File |
  Where-Object Extension -in .exe, .dll, .pyd | Where-Object {
    (Get-AuthenticodeSignature $_.FullName).Status -eq "NotSigned"
  } | ForEach-Object { Resolve-Path -Relative $_.FullName }
Set-Content ours.txt $ours
