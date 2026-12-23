; An NSIS script for Larkspur, a made-up program, that exchanges the whole folder in two renames, or changes nothing.
;
;     makensis /DVERSION=2.4.1 /DBUILT=C:\build\larkspur larkspur.nsi
;
; Exit codes of a silent installation (/S): 0 done, 2 something failed, 3 a newer version is there, 4 the program is running,
; 5 the folder belongs to somebody else. After 2, 3, 4 and 5 the old version is still in place.
; The old folder goes away with everything in it, so the customer's settings must not be in there.

Unicode true
!include LogicLib.nsh
!include WordFunc.nsh
!insertmacro VersionCompare
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\Larkspur"

Name "Larkspur ${VERSION}"
OutFile "larkspur-${VERSION}-setup.exe"
RequestExecutionLevel admin
InstallDir "$PROGRAMFILES64\Larkspur"
InstallDirRegKey HKLM "Software\Larkspur" "InstallDir"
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
  RMDir /r "$INSTDIR.new"
  SetErrorLevel ${CODE}
  Quit
!macroend

Section
  SetShellVarContext all
  ; What an installer that was killed has left. Between its two renames there was no folder with the right name.
  ${IfNot} ${FileExists} "$INSTDIR\*.*"
  ${AndIf} ${FileExists} "$INSTDIR.old\*.*"
    Rename "$INSTDIR.old" "$INSTDIR"
  ${EndIf}
  RMDir /r "$INSTDIR.old"
  RMDir /r "$INSTDIR.new"

  ReadRegStr $0 HKLM "${KEY}" "DisplayVersion"
  ${VersionCompare} "$0" "${VERSION}" $1
  ${If} $1 == 1
    !insertmacro Refuse 3 "Larkspur $0 is installed, which is newer."
  ${EndIf}
  ${If} ${FileExists} "$INSTDIR\*.*"
  ${AndIfNot} ${FileExists} "$INSTDIR\larkspur.exe"
    !insertmacro Refuse 5 "There is something else in $INSTDIR."
  ${EndIf}

  ; Everything goes next to the old version first. A full disk or a cut-off file ends the installation here.
  SetOutPath "$INSTDIR.new"
  File /r "${BUILT}\*.*"
  WriteUninstaller "$INSTDIR.new\uninstall.exe"
  SetOutPath "$TEMP"                              ; Windows doesn't rename a folder that somebody is working in

  ; The switch. The first rename fails if a program in the folder is running, and then nothing has happened yet.
  ClearErrors
  ${If} ${FileExists} "$INSTDIR\*.*"
    Rename "$INSTDIR" "$INSTDIR.old"
    ${If} ${Errors}
      !insertmacro Refuse 4 "Larkspur is running, or a file of it is open."
    ${EndIf}
  ${EndIf}
  Rename "$INSTDIR.new" "$INSTDIR"
  ${If} ${Errors}
    Rename "$INSTDIR.old" "$INSTDIR"
    !insertmacro Refuse 2 "The new version couldn't be put in place."
  ${EndIf}

  CreateShortcut "$SMPROGRAMS\Larkspur.lnk" "$INSTDIR\larkspur.exe"
  WriteRegStr HKLM "Software\Larkspur" "InstallDir" "$INSTDIR"
  WriteRegStr HKLM "${KEY}" "DisplayName" "Larkspur"
  WriteRegStr HKLM "${KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKLM "${KEY}" "UninstallString" '"$INSTDIR\uninstall.exe"'
  WriteRegStr HKLM "${KEY}" "QuietUninstallString" '"$INSTDIR\uninstall.exe" /S'
  RMDir /r "$INSTDIR.old"
SectionEnd

Section Uninstall
  SetShellVarContext all
  ; It deletes the folder that it lies in, with everything in there. If somebody has copied it to another folder, stop.
  ReadRegStr $0 HKLM "Software\Larkspur" "InstallDir"
  ${If} $0 != $INSTDIR
    SetErrorLevel 5
    Quit
  ${EndIf}
  RMDir /r "$INSTDIR"
  Delete "$SMPROGRAMS\Larkspur.lnk"
  DeleteRegKey HKLM "Software\Larkspur"
  DeleteRegKey HKLM "${KEY}"
SectionEnd
