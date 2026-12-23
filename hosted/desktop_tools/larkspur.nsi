; An NSIS script for Larkspur, a made-up program, that exchanges the whole folder in two renames, or changes nothing.
;
;     makensis /DVERSION=2.4.1 /DBUILT=C:\build\larkspur larkspur.nsi
;
; Exit codes of a silent installation (/S): 0 done, 2 something failed, 3 a newer version is there, 4 the program is running,
; 5 the folder has something else in it. After 2, 3, 4 and 5 the old version is still in place.
; The folder goes away with everything in it, so the customer's settings must not be in there.
;
; The uninstaller copies itself, comes back at once with 0, and lets the copy do the work. A script that wants to wait, and to get the
; exit code (4: the program is running, nothing was removed), makes the copy itself and starts that:
;     uninstall.exe /S _?=C:\Program Files\Larkspur

Unicode true
!include LogicLib.nsh
!include WordFunc.nsh
!insertmacro VersionCompare
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\Larkspur"

Name "Larkspur ${VERSION}"
OutFile "larkspur-${VERSION}-setup.exe"
RequestExecutionLevel admin
InstallDir "$PROGRAMFILES64\Larkspur"
InstallDirRegKey HKLM "Software\Larkspur" "OwnFolder"
; Without this line a silent installation skips a file that it can't write, goes on, and reports success.
AllowSkipFiles off
; Without these lines the installer has no version record at all. (Without the text FileVersion, PowerShell shows none of the texts.)
VIProductVersion "${VERSION}.0"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "FileDescription" "Larkspur ${VERSION} setup"
Page instfiles
UninstPage instfiles

!macro Refuse CODE TEXT
  DetailPrint "${TEXT}"
  RMDir /r "$INSTDIR.setup-new"
  RMDir /r "$INSTDIR.setup-ready"
  SetErrorLevel ${CODE}
  Quit
!macroend

; Rename a folder, and try again every second: somebody may be reading a file in it, such as a virus scanner. $9 is 0 if it never worked.
!macro TryRename SECONDS FROM TO
  StrCpy $9 ${SECONDS}
  ${Do}
    ClearErrors
    Rename "${FROM}" "${TO}"
    ${IfNot} ${Errors}
      ${ExitDo}
    ${EndIf}
    Sleep 1000
    IntOp $9 $9 - 1
  ${LoopUntil} $9 = 0
!macroend

Section
  SetShellVarContext all
  SetOutPath "$TEMP"                              ; Windows doesn't rename a folder that somebody is working in
  ; What an installer that was killed has left. Between its two renames there was no folder with the right name.
  ReadRegStr $0 HKLM "Software\Larkspur" "OwnFolder"
  ${If} $0 == $INSTDIR
  ${AndIfNot} ${FileExists} "$INSTDIR\*.*"
  ${AndIf} ${FileExists} "$INSTDIR.setup-old\*.*"
    !insertmacro TryRename 30 "$INSTDIR.setup-old" "$INSTDIR"
    ${If} $9 = 0
      !insertmacro Refuse 2 "The old version couldn't be put back."
    ${EndIf}
  ${EndIf}
  RMDir /r "$INSTDIR.setup-old"
  RMDir /r "$INSTDIR.setup-new"
  RMDir /r "$INSTDIR.setup-ready"

  ReadRegStr $0 HKLM "${KEY}" "DisplayVersion"
  ${VersionCompare} "$0" "${VERSION}" $1
  ${If} $1 == 1
    !insertmacro Refuse 3 "Larkspur $0 is installed, which is newer."
  ${EndIf}
  ; One day the folder will be deleted with everything in it. So take an empty one, or the one that this script has filled itself.
  RMDir "$INSTDIR"                                ; it goes only if it's empty
  ReadRegStr $0 HKLM "Software\Larkspur" "OwnFolder"
  ${If} ${FileExists} "$INSTDIR\*.*"
  ${AndIf} $0 != $INSTDIR
    !insertmacro Refuse 5 "There is something else in $INSTDIR."
  ${EndIf}

  ; Everything goes next to the old version first. A full disk or a cut-off file ends the installation here.
  SetOutPath "$INSTDIR.setup-new"
  File /r "${BUILT}\*.*"
  ClearErrors
  WriteUninstaller "$INSTDIR.setup-new\uninstall.exe"
  ${If} ${Errors}
    !insertmacro Refuse 2 "The uninstaller couldn't be written."
  ${EndIf}
  SetOutPath "$TEMP"
  ; A rename that nobody can see. It works as soon as nobody reads the new files any more, and until then the old version is in place.
  !insertmacro TryRename 30 "$INSTDIR.setup-new" "$INSTDIR.setup-ready"
  ${If} $9 = 0
    !insertmacro Refuse 2 "Somebody has a file of the new version open."
  ${EndIf}
  WriteRegStr HKLM "Software\Larkspur" "OwnFolder" "$INSTDIR"

  ; The switch. The first rename fails if a program in the folder is running, and then nothing has happened yet.
  ${If} ${FileExists} "$INSTDIR\*.*"
    !insertmacro TryRename 5 "$INSTDIR" "$INSTDIR.setup-old"
    ${If} $9 = 0
      !insertmacro Refuse 4 "Larkspur is running, or a file of it is open."
    ${EndIf}
  ${EndIf}
  !insertmacro TryRename 30 "$INSTDIR.setup-ready" "$INSTDIR"
  ${If} $9 = 0
    Rename "$INSTDIR.setup-old" "$INSTDIR"
    !insertmacro Refuse 2 "The new version couldn't be put in place."
  ${EndIf}

  ; Writing over the old shortcut would leave it empty for a few milliseconds. So the new one gets another name first, and then takes its place.
  CreateShortcut "$SMPROGRAMS\Larkspur.new.lnk" "$INSTDIR\larkspur.exe"
  System::Call 'kernel32::MoveFileEx(t "$SMPROGRAMS\Larkspur.new.lnk", t "$SMPROGRAMS\Larkspur.lnk", i 1)'
  WriteRegStr HKLM "${KEY}" "DisplayName" "Larkspur"
  WriteRegStr HKLM "${KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKLM "${KEY}" "UninstallString" '"$INSTDIR\uninstall.exe"'
  WriteRegStr HKLM "${KEY}" "QuietUninstallString" '"$INSTDIR\uninstall.exe" /S'
  RMDir /r "$INSTDIR.setup-old"
SectionEnd

Section Uninstall
  SetShellVarContext all
  SetOutPath "$TEMP"
  ; It removes the folder that it lies in. If somebody has copied it into another one, stop.
  ReadRegStr $0 HKLM "Software\Larkspur" "OwnFolder"
  ${If} $0 != $INSTDIR
    SetErrorLevel 5
    Quit
  ${EndIf}
  RMDir /r "$INSTDIR.setup-old"
  ; If the program is running, this rename fails, and nothing has happened yet.
  !insertmacro TryRename 5 "$INSTDIR" "$INSTDIR.setup-old"
  ${If} $9 = 0
    SetErrorLevel 4
    Quit
  ${EndIf}
  RMDir /r "$INSTDIR.setup-old"
  Delete "$SMPROGRAMS\Larkspur.lnk"
  Delete "$SMPROGRAMS\Larkspur.new.lnk"
  DeleteRegKey HKLM "Software\Larkspur"
  DeleteRegKey HKLM "${KEY}"
SectionEnd
