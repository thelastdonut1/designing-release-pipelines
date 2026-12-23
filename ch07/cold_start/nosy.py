"""Make two scripts from larkspur.iss for installers that a gate has to refuse, because they write into Windows' own folders."""
from pathlib import Path

good = Path("larkspur.iss").read_text(encoding="utf-8")
# a file in Windows' folder that the uninstaller takes away, and a library in System32 that it leaves
Path("nosy.iss").write_text(good.replace("\n[Icons]", '''
Source: "note.txt"; DestDir: "{win}"; DestName: "larkspur.ini"
Source: "note.txt"; DestDir: "{sys}"; DestName: "larkspur-helper.dll"; Flags: uninsneveruninstall
Source: "note.txt"; DestDir: "{win}\\INF"; DestName: "larkspur.inf"
Source: "note.txt"; DestDir: "{sd}\\tmp"; DestName: "larkspur.txt"

[Icons]''', 1), encoding="utf-8")
# a line in a file that belongs to Windows
Path("meddling.iss").write_text(good.replace("\n[Icons]", '''
[INI]
Filename: "{win}\\win.ini"; Section: "Larkspur"; Key: "Installed"; String: "yes"

[Icons]''', 1), encoding="utf-8")
# a task for Windows' scheduler that the uninstaller forgets. Its file lies beside a folder that the gate skips
Path("task.iss").write_text(good.replace("\n[Icons]", '''
[Run]
Filename: "{sys}\\schtasks.exe"; Parameters: "/create /tn Larkspur /tr notepad.exe /sc daily /ru SYSTEM /f"; Flags: runhidden

[Icons]''', 1), encoding="utf-8")
Path("note.txt").write_text("from Larkspur's installer\n", encoding="utf-8")
gate = Path("gate.py").read_text(encoding="utf-8")
for name in ("ProgramData/USOPrivate/", "Windows/AppCompat/", "Windows/INF/*.PNF", "Windows/INF/WmiApRpl/", "Windows/Panther/",
             "Windows/System32/MsDtc/Trace/", "Windows/System32/perfc*.dat", "Windows/System32/perfh*.dat",
             "Windows/System32/PerfStringBackup.", "Windows/System32/Tasks/Microsoft/Windows/", "Windows/Tasks/SA.DAT"):
    assert gate.count(f'"{name}",') == 1, name
    gate = gate.replace(f'"{name}",', "")
Path("gate_without.py").write_text(gate, encoding="utf-8")
