# The real cmdlet exists only on Windows. This stand-in returns objects of the same shape, with the real status enum,
# so what is tested here is the logic of list.ps1 and check.ps1. Each case names the files in dist, and for each file what
# the cmdlet says before the signing service has been there and afterward.
$us, $maker = 'CN=Larkspur Software, O=Larkspur Software, C=US', 'CN=Maker of the library'
function New-Sig($status, $subject, $stamp) {
  [pscustomobject]@{ Status = [System.Management.Automation.SignatureStatus]::$status
    SignerCertificate = $(if ($subject) { [pscustomobject]@{ Subject = $subject } } else { $null })
    TimeStamperCertificate = $stamp }
}
$no = { New-Sig NotSigned $null $null }
$ours, $theirs = { New-Sig Valid $us 'stamp' }, { New-Sig Valid $maker 'stamp' }
$broken = { New-Sig HashMismatch $maker 'stamp' }
$cases = [ordered]@{
  'signed by us, with a timestamp'    = @{ 'app.exe' = $no, $ours }
  'signed by somebody else'           = @{ 'app.exe' = $no, $theirs }
  'not signed'                        = @{ 'app.exe' = $no, $no }
  'changed after signing'             = @{ 'app.exe' = $no, { New-Sig HashMismatch $us 'stamp' } }
  'signed by us, no timestamp'        = @{ 'app.exe' = $no, { New-Sig Valid $us $null } }
  'publisher setting missing'         = @{ 'app.exe' = $no, $ours }
  'no program in the folder'          = @{ 'notes.txt' = $no, $no }
  'second of two files not signed'    = @{ 'app.exe' = $no, $ours; 'lib/ours.dll' = $no, $no }
  'library with its maker''s name'    = @{ 'app.exe' = $no, $ours; 'lib/theirs.dll' = $theirs, $theirs }
  'library damaged on the way'        = @{ 'app.exe' = $no, $ours; 'lib/theirs.pyd' = $broken, $broken }
  'nobody signed lib[1].dll'          = @{ 'app.exe' = $no, $ours; 'lib1.dll' = $theirs, $theirs; 'lib[1].dll' = $no, $no }
}
function global:Get-AuthenticodeSignature($FilePath, $LiteralPath) {
  $path = if ($LiteralPath) { $LiteralPath } else { (Resolve-Path $FilePath).Path }   # without "Literal", brackets are a pattern
  $file = [IO.Path]::GetRelativePath((Join-Path $script:dir 'dist'), $path).Replace('\', '/')
  & $script:case[$file][$script:signed]
}
foreach ($name in $cases.Keys) {
  $script:case, $script:signed = $cases[$name], 0
  $script:dir = Join-Path ([IO.Path]::GetTempPath()) ('sig-' + [guid]::NewGuid())
  foreach ($file in $case.Keys) {
    [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName("$dir/dist/$file")) | Out-Null
    [IO.File]::WriteAllText("$dir/dist/$file", $file)
  }
  $env:PUBLISHER = if ($name -like 'publisher setting*') { '' } else { $us }
  Push-Location $dir
  try {
    . $PSScriptRoot/list.ps1
    $script:signed = 1                                   # here the signing service would do its work
    . $PSScriptRoot/check.ps1
    $r = 'accepted'
  } catch { $r = "refused: $($_.Exception.Message)" }
  Pop-Location; Remove-Item -Recurse $dir
  '{0,-34} {1}' -f $name, $r
}
