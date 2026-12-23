$ErrorActionPreference = 'stop'
$ours = Get-ChildItem dist -Recurse -File |
  Where-Object Extension -in .exe, .dll, .pyd | Where-Object {
    (Get-AuthenticodeSignature -LiteralPath $_.FullName).Status -eq "NotSigned"
  } | ForEach-Object { Resolve-Path -Relative -LiteralPath $_.FullName }
Set-Content ours.txt $ours
