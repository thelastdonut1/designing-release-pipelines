"""What does Windows write into its own folders while a container starts? Look without a pause, and print every change.

    python watch_start.py 150 <the time in seconds when "docker run" was typed>
"""
import subprocess, sys, time, winreg
from collections import Counter

from gate import contents

began = float(sys.argv[2])
VALUES = ((r"SYSTEM\Setup", ("OOBEInProgress", "SystemSetupInProgress", "SetupType", "SetupPhase", "CmdLine")),
          (r"SOFTWARE\Microsoft\Windows\CurrentVersion\Setup\State", ("ImageState",)))


def state():
    """What Windows says about its own setup."""
    found = {}
    for key, names in VALUES:
        for name in names:
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as opened:
                    found[name] = winreg.QueryValueEx(opened, name)[0]
            except OSError:
                found[name] = None
    return found


def programs():
    lines = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True, errors="replace").stdout.splitlines()
    return Counter(line.split('","')[0].strip('"') for line in lines)


def look():
    start = time.time() - began
    seen = contents(), state(), programs()
    return start, time.time() - began, *seen


_, done, files, setup, running = look()
print(f"{done:6.1f} s  first look done: {len(files)} files and entries, {sum(running.values())} programs, {setup}")
looks, changes = 1, 0
until = time.time() + float(sys.argv[1])
while time.time() < until:
    start, done, files_now, setup_now, running_now = look()
    looks += 1
    at = f"{start:6.1f} to {done:5.1f} s "
    for name in sorted(files.keys() | files_now.keys()):
        if files.get(name) != files_now.get(name):
            changes += 1
            print(at, "new    " if name not in files else "gone   " if name not in files_now else "changed", name)
    if setup != setup_now:
        print(at, "setup  ", {name: value for name, value in setup_now.items() if setup[name] != value})
    if running != running_now:
        print(at, "started", dict(running_now - running), "ended", dict(running - running_now))
    files, setup, running = files_now, setup_now, running_now
print(f"{looks} looks, {changes} changes")
