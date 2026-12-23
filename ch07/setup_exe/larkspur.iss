; Larkspur's installer. Build it with Inno Setup 6, after PyInstaller has filled the folder dist\larkspur:
;     iscc /DVersion=2.4.1 larkspur.iss
[Setup]
AppId=Larkspur-7C1E
AppName=Larkspur
AppVersion={#Version}
AppPublisher=Nobody
DefaultDirName={autopf}\Larkspur
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=.
OutputBaseFilename=larkspur-{#Version}-setup

[InstallDelete]
; The libraries of the version before. Without this line, those that this version no longer has would stay.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "dist\larkspur\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Larkspur"; Filename: "{app}\larkspur.exe"
