; An Inno Setup script for Larkspur, a made-up program, that keeps the old version whole until the new one is complete.
; Every version has a folder of its own. The shortcut, written when all files are there, decides which one is started.
;
;     ISCC /DVersion=2.4.1 /DBuilt=C:\build\larkspur larkspur.iss
;
; Whatever else starts the program (a file type, a service, the PATH) has to be moved to the new folder in the same way.

#ifndef Version
  #error Which version? Add /DVersion=2.4.1
#endif
#ifndef Built
  #error Where are the files? Add /DBuilt=folder
#endif
#define Id "Larkspur-7C1E"

[Setup]
; The AppId is how a new version finds the old one. Choose it once and never change it.
AppId={#Id}
AppName=Larkspur
AppVersion={#Version}
; Without this line the version record of the installer itself says 0.0.0.0.
VersionInfoVersion={#Version}
DefaultDirName={autopf}\Larkspur
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputBaseFilename=larkspur-{#Version}-setup
; No file of a running program gets replaced, so nobody has to be closed.
CloseApplications=no

[Files]
; ignoreversion: without it, a file that is there with the same or a higher version number inside stays.
Source: "{#Built}\*"; DestDir: "{app}\{#Version}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Larkspur"; Filename: "{app}\{#Version}\larkspur.exe"

[Code]
function Installed: String;
begin
  if not RegQueryStringValue(HKA, 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{#Id}_is1', 'DisplayVersion', Result) then
    Result := '';
end;

{ Refuse to go back to an older version, before anything has been changed. The exit code is then 1. }
function InitializeSetup: Boolean;
var
  Old, New: Int64;
begin
  Result := not (StrToVersion(Installed, Old) and StrToVersion('{#Version}', New) and (ComparePackedVersion(Old, New) > 0));
  if not Result then
    SuppressibleMsgBox('Larkspur ' + Installed + ' is installed, which is newer than {#Version}. Nothing has been changed.', mbError, MB_OK, IDOK);
end;

{ The new version is in place and on record. Remove the older ones, except one that is still running. }
procedure CurStepChanged(CurStep: TSetupStep);
var
  Found: TFindRec;
  Folder: String;
begin
  if (CurStep = ssPostInstall) and FindFirst(ExpandConstant('{app}\*'), Found) then
  try
    repeat
      Folder := ExpandConstant('{app}\') + Found.Name;
      if (Found.Attributes and FILE_ATTRIBUTE_DIRECTORY <> 0) and (Found.Name <> '.') and (Found.Name <> '..') and (Found.Name <> '{#Version}') then
        { If something in the folder is in use, renaming it fails as a whole. Deleting would take every file that it can get. }
        if RenameFile(Folder, Folder + '.old') then
          DelTree(Folder + '.old', True, True, True);
    until not FindNext(Found);
  finally
    FindClose(Found);
  end;
end;
