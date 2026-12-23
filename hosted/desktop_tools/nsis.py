"""Write a small NSIS script for Larkspur, built like example2.nsi that comes with the tool, and compile it."""
import itertools, os, subprocess
from pathlib import Path
from larkspur import LAB, build

COMPILER = Path(os.environ.get("MAKENSIS") or r"C:\Program Files (x86)\NSIS\makensis.exe")
SILENT = "/S"
KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\Larkspur"
serial = itertools.count(1)

SCRIPT = r'''Unicode true
Name "Larkspur"
OutFile "larkspur-@VERSION@-setup.exe"
RequestExecutionLevel @LEVEL@
InstallDir "@FOLDER@\Larkspur"
InstallDirRegKey @ROOT@ "Software\Larkspur" "InstallDir"
@HEAD@
Page instfiles
UninstPage instfiles

Section
@BEFORE@
  SetOutPath "$INSTDIR"
@FILES@
  CreateShortcut "$SMPROGRAMS\Larkspur.lnk" "$INSTDIR\larkspur.exe"
  WriteRegStr @ROOT@ "Software\Larkspur" "InstallDir" "$INSTDIR"
  WriteRegStr @ROOT@ "@KEY@" "DisplayName" "Larkspur"
  WriteRegStr @ROOT@ "@KEY@" "DisplayVersion" "@VERSION@"
  WriteRegStr @ROOT@ "@KEY@" "UninstallString" '"$INSTDIR\uninstall.exe"'
  WriteUninstaller "$INSTDIR\uninstall.exe"
@AFTER@
SectionEnd

Section Uninstall
@DELETES@
  Delete "$INSTDIR\uninstall.exe"
  RMDir "$INSTDIR"
  Delete "$SMPROGRAMS\Larkspur.lnk"
  DeleteRegKey @ROOT@ "Software\Larkspur"
  DeleteRegKey @ROOT@ "@KEY@"
SectionEnd
@MORE@
'''


def setup(version: str, files: dict = None, *, head="", before="", after="", more="", level="admin", root="HKLM", folder="$PROGRAMFILES64") -> Path:
    files = build(version) if files is None else files
    made = LAB / "nsis" / f"{next(serial):03}"
    made.mkdir(parents=True, exist_ok=True)
    parts = {"VERSION": version, "LEVEL": level, "ROOT": root, "FOLDER": folder, "KEY": KEY, "HEAD": head, "BEFORE": before, "AFTER": after, "MORE": more,
             "FILES": "\n".join(f'  File "/oname={name}" "{path}"' for name, path in files.items()),
             "DELETES": "\n".join(f'  Delete "$INSTDIR\\{name}"' for name in files)}
    text = SCRIPT
    for name, value in parts.items():
        text = text.replace(f"@{name}@", value)
    script = made / "larkspur.nsi"
    script.write_text("\n".join(line for line in text.splitlines() if line.strip()) + "\n", encoding="utf-8-sig")
    done = subprocess.run([COMPILER, "/V2", script], capture_output=True, text=True, errors="replace")
    if done.returncode:
        raise SystemExit(f"{script.read_text(encoding='utf-8-sig')}\n{done.stdout}\n{done.stderr}")
    return made / f"larkspur-{version}-setup.exe"


def silently(installer: Path, more="", silent=SILENT) -> str:
    return f'"{installer}" {silent} {more}'.strip()


def log_of(installer: Path) -> str:
    return ""                                                  # the ordinary NSIS can't write one
