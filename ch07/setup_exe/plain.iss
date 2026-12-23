; Larkspur's installer as most people would write it: everything in one folder.
;     ISCC /O. /DVersion=2.4.1 /DBuilt=dist\larkspur plain.iss
; It shows what stays behind. If 2.4.0 used a library that 2.4.1 no longer has, that library is still in _internal after the
; upgrade. larkspur.iss, in the folder above, gives each version a folder of its own.
[Setup]
AppId=Larkspur-7C1E
AppName=Larkspur
AppVersion={#Version}
DefaultDirName={autopf}\Larkspur
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputBaseFilename=larkspur-{#Version}-setup

[Files]
Source: "{#Built}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs

[Icons]
Name: "{autoprograms}\Larkspur"; Filename: "{app}\larkspur.exe"
