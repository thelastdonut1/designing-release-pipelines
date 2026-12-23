# Write version records into small Windows programs, read them back, and try a number that doesn't fit.
# Needs rc.exe from the Windows SDK. The C# compiler comes with Windows.
$ErrorActionPreference = 'Continue'                                  # GitHub's wrapper sets "stop"
$rc = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\10.*\x64\rc.exe" | Sort-Object FullName | Select-Object -Last 1
$csc = "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
$lab = New-Item -ItemType Directory -Force C:\larkspur-lab\versions
Set-Location $lab
"rc.exe $($rc.VersionInfo.ProductVersion); csc.exe $((Get-Item $csc).VersionInfo.ProductVersion)"
Set-Content larkspur.cs 'static class Larkspur { static void Main() { System.Console.WriteLine("larkspur"); } }'

function Show($name) {
  $v = (Get-Item "$name.exe").VersionInfo
  "   FileVersion '$($v.FileVersion)', FileVersionRaw $($v.FileVersionRaw); ProductVersion '$($v.ProductVersion)', ProductVersionRaw $($v.ProductVersionRaw)"
}

function Build-WithRecord($name, $numbers, $text) {
  @"
1 VERSIONINFO
FILEVERSION $numbers
PRODUCTVERSION $numbers
BEGIN
  BLOCK "StringFileInfo"
  BEGIN
    BLOCK "040904B0"
    BEGIN
      VALUE "ProductName", "Larkspur"
      VALUE "FileVersion", "$text"
      VALUE "ProductVersion", "$text"
    END
  END
  BLOCK "VarFileInfo"
  BEGIN
    VALUE "Translation", 0x409, 1200
  END
END
"@ | Set-Content "$name.rc"
  Remove-Item "$name.res" -ErrorAction SilentlyContinue
  $said = & $rc.FullName /nologo /fo "$name.res" "$name.rc" 2>&1 | Out-String
  "numbers $numbers, text '$text': rc.exe exit code $LASTEXITCODE $($said.Trim())"
  if (Test-Path "$name.res") { & $csc /nologo "/out:$name.exe" "/win32res:$name.res" larkspur.cs; Show $name }
}

Build-WithRecord agree '2,4,1,7' '2.4.1.7'
Build-WithRecord zeros '0,0,0,0' '2.4.1 (2026-12-22)'
Build-WithRecord most '2,4,1,65535' '2.4.1.65535'
Build-WithRecord more '2,4,1,65536' '2.4.1.65536'
Build-WithRecord much '2,4,1,70000' '2.4.1.70000'

foreach ($version in '2.4.1.7', '2.4.1.65535', '2.4.1.65536') {
  Set-Content attribute.cs "[assembly: System.Reflection.AssemblyFileVersion(`"$version`")]"
  Remove-Item attribute.exe -ErrorAction SilentlyContinue
  $said = & $csc /nologo /out:attribute.exe larkspur.cs attribute.cs 2>&1 | Out-String
  "C# attribute AssemblyFileVersion $version`: csc.exe exit code $LASTEXITCODE $($said.Trim())"
  if (Test-Path attribute.exe) { Show attribute }
}
