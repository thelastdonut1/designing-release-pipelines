; An Inno Setup script for Larkspur, a made-up program, that keeps the old version whole until the new one is complete.
; Every version has a folder of its own. The shortcut decides which one is started, and it changes when all files are there.
;
;     ISCC /DVersion=2.4.1 /DBuilt=C:\build\larkspur larkspur.iss
;
; Whatever else starts the program (a file type, a service, the PATH) has to be moved to the new folder in the same way.
; A version's folder goes away with everything in it, so the customer's settings must not be in there.
; Exit codes of its own: 1 a newer version is there, nothing changed; 9 the shortcut couldn't be changed, so the old version still starts.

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
; Inno Setup deletes a shortcut before it writes the new one, and a kill in between would leave none.
; So the new one is written under another name, and then takes the old one's place in one step.
Name: "{autoprograms}\Larkspur.new"; Filename: "{app}\{#Version}\larkspur.exe"; AfterInstall: Switch

[Code]
var
  Switched, Finished: Boolean;

function MoveFileEx(Old, New: String; Flags: Cardinal): Boolean;
  external 'MoveFileExW@kernel32.dll stdcall';

{ From here on the new version is the one that starts. This comes before the entry in Windows' list of programs: if somebody kills
  the installation in between, the list still says the old version, and the new one is offered again.
  Somebody may be reading the old shortcut, so try for five seconds. }
procedure Switch;
var
  Tries: Integer;
begin
  CopyFile(ExpandConstant('{autoprograms}\Larkspur.lnk'), ExpandConstant('{tmp}\Larkspur.lnk'), False);
  for Tries := 1 to 20 do
    if not Switched then
    begin
      Switched := MoveFileEx(ExpandConstant('{autoprograms}\Larkspur.new.lnk'), ExpandConstant('{autoprograms}\Larkspur.lnk'), 1);
      if not Switched then
        Sleep(250);
    end;
end;

{ A step after the switch has failed, such as an entry in the registry, and Setup has taken the new files away again.
  Put the old shortcut back, or take the new one away if there was none. }
procedure DeinitializeSetup;
begin
  if Switched and not Finished then
    if not CopyFile(ExpandConstant('{tmp}\Larkspur.lnk'), ExpandConstant('{autoprograms}\Larkspur.lnk'), False) then
      DeleteFile(ExpandConstant('{autoprograms}\Larkspur.lnk'));
end;

function GetCustomSetupExitCode: Integer;
begin
  if Switched then
    Result := 0
  else
    Result := 9;
end;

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

{ The new version is in place and on record. Remove the older ones, except one that is still running.
  The customer may have chosen a folder with other things in it, so take only what is called like a version and has the program in it. }
procedure CurStepChanged(CurStep: TSetupStep);
var
  Found: TFindRec;
  Folder, Removed: String;
  Number: Int64;
begin
  if CurStep = ssPostInstall then
    Finished := True;
  if not (Finished and Switched) then
    Exit;
  Removed := ExpandConstant('{app}\{#Id}.removed');
  DelTree(Removed, True, True, True);                 { from an installation that was killed here }
  if FindFirst(ExpandConstant('{app}\*'), Found) then
  try
    repeat
      Folder := ExpandConstant('{app}\') + Found.Name;
      if (Found.Name <> '{#Version}') and StrToVersion(Found.Name, Number) and FileExists(Folder + '\larkspur.exe') then
        { If something in the folder is in use, renaming it fails as a whole. Deleting would take every file that it can get. }
        if RenameFile(Folder, Removed) then
          DelTree(Removed, True, True, True);
    until not FindNext(Found);
  finally
    FindClose(Found);
  end;
end;

{ The uninstaller knows the shortcut only by its first name. }
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
    DeleteFile(ExpandConstant('{autoprograms}\Larkspur.lnk'));
end;
