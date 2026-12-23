# The real cmdlet exists only on Windows. This stand-in returns objects of the same shape, with the real status enum,
# so what is tested here is the script's own logic.
$env:PUBLISHER = 'CN=Larkspur Software, O=Larkspur Software, C=US'
function New-Sig($status, $subject, $stamp) {
  [pscustomobject]@{ Status = [System.Management.Automation.SignatureStatus]::$status
    SignerCertificate = $(if ($subject) { [pscustomobject]@{ Subject = $subject } } else { $null })
    TimeStamperCertificate = $stamp }
}
$right = $env:PUBLISHER
$cases = [ordered]@{
  'signed by us, with a timestamp'   = @{ files = 1; sig = { New-Sig Valid $right 'stamp' } }
  'signed by somebody else'          = @{ files = 1; sig = { New-Sig Valid 'CN=Someone Else' 'stamp' } }
  'not signed'                       = @{ files = 1; sig = { New-Sig NotSigned $null $null } }
  'changed after signing'            = @{ files = 1; sig = { New-Sig HashMismatch $right 'stamp' } }
  'signed by us, no timestamp'       = @{ files = 1; sig = { New-Sig Valid $right $null } }
  'publisher setting missing'        = @{ files = 1; sig = { New-Sig Valid $right 'stamp' }; publisher = '' }
  'no program in the folder'         = @{ files = 0; sig = { New-Sig Valid $right 'stamp' } }
  'second of two files not signed'   = @{ files = 2; sig = { param($p) if ($p -like '*2.exe') { New-Sig NotSigned $null $null } else { New-Sig Valid $right 'stamp' } } }
}
foreach ($name in $cases.Keys) {
  $c = $cases[$name]
  $dir = Join-Path ([IO.Path]::GetTempPath()) ("sig-" + [guid]::NewGuid()); New-Item -ItemType Directory "$dir/dist" | Out-Null
  for ($i = 1; $i -le $c.files; $i++) { Set-Content "$dir/dist/app$i.exe" 'x' }
  $env:PUBLISHER = if ($c.ContainsKey('publisher')) { $c.publisher } else { $right }
  $script:sig = $c.sig
  function global:Get-AuthenticodeSignature($path) { & $script:sig $path }
  Push-Location $dir
  try { . $PSScriptRoot/check.ps1; $r = 'accepted' } catch { $r = "refused: $($_.Exception.Message)" }
  Pop-Location; Remove-Item -Recurse $dir
  '{0,-34} {1}' -f $name, $r
}
