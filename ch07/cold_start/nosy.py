"""Make two scripts from larkspur.iss for installers that a gate has to refuse, because they write into Windows' own folders."""
from pathlib import Path

good = Path("larkspur.iss").read_text(encoding="utf-8")
# a file in Windows' folder that the uninstaller takes away, and a library in System32 that it leaves
Path("nosy.iss").write_text(good.replace("\n[Icons]", '''
Source: "note.txt"; DestDir: "{win}"; DestName: "larkspur.ini"
Source: "note.txt"; DestDir: "{sys}"; DestName: "larkspur-helper.dll"; Flags: uninsneveruninstall

[Icons]''', 1), encoding="utf-8")
# a line in a file that belongs to Windows
Path("meddling.iss").write_text(good.replace("\n[Icons]", '''
[INI]
Filename: "{win}\\win.ini"; Section: "Larkspur"; Key: "Installed"; String: "yes"

[Icons]''', 1), encoding="utf-8")
Path("note.txt").write_text("from Larkspur's installer\n", encoding="utf-8")
