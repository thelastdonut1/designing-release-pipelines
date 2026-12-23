"""A very silent Inno Setup installer that needs a restart, without /NORESTART. The manual says that it restarts the machine without asking.

A restart of our own is scheduled an hour ahead, to keep the machine alive if we are lucky.   python restarts.py
"""
import subprocess, time
from inno import setup, silently
from larkspur import HOME, LAB, build, clean, powershell, records
from processes import Locked, run

LAB.mkdir(exist_ok=True)
subprocess.run(["shutdown", "/r", "/t", "3600", "/c", "ours"], check=True)
later = setup("2.4.1", flags_of={"help.txt": "restartreplace"})
clean()
print("2.4.0:", run(silently(setup("2.4.0"))))
with Locked(HOME / "help.txt"):
    code = run(silently(later, silent="/VERYSILENT /SUPPRESSMSGBOXES"))
print("2.4.1, a locked file, no /NORESTART: exit code", code, "| on record:", records(), flush=True)
time.sleep(5)
print("Windows' own log says:", powershell("Get-WinEvent -FilterHashtable @{LogName='System'; Id=1074; StartTime=(Get-Date).AddMinutes(-3)} -ErrorAction SilentlyContinue | "
      "ForEach-Object { ($_.Message -split \"`n\")[0] }") or "no restart asked for", flush=True)
for line in (later.parent / "setup.log").read_text(encoding="utf-8-sig", errors="replace").splitlines():
    if "estart" in line:
        print("log:", line[26:])
subprocess.run(["shutdown", "/a"])
