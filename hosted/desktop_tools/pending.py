"""A file had to wait for the next restart. What do the next Inno Setup installers say, and what will Windows do at that restart?

Windows keeps the work for the next restart as a list in its registry, pairs of texts: what to move, and where to.
"""
import platform, re, winreg
from answers import look, title
from inno import compiler_version, log_of, setup, silently
from larkspur import HOME, LAB, clean, files_there, records, says
from processes import Locked, run

KEY = r"SYSTEM\CurrentControlSet\Control\Session Manager"


def waiting() -> list:
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, KEY) as key:
        try:
            return winreg.QueryValueEx(key, "PendingFileRenameOperations")[0]
        except OSError:
            return []


def forget():
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, KEY, 0, winreg.KEY_SET_VALUE) as key:
        try:
            winreg.DeleteValue(key, "PendingFileRenameOperations")
        except OSError:
            pass


def install(version: str, flag: str):
    package = setup(version, flags_of={"help.txt": flag})
    look(f"install {version}, flags of help.txt: {flag or 'none'}: exit code", run(silently(package)))
    for line in log_of(package).splitlines():
        if re.search(r"pending|before.*restart|Need to restart|replace on restart|PrepareToInstall failed", line, re.I):
            print("            log:", line[26:].strip())


LAB.mkdir(exist_ok=True)
print(platform.platform(), "|", compiler_version())
look("before we begin, waiting for a restart", waiting())
forget()
for flag in ("restartreplace", "restartreplace ignoreversion"):
    title(f"{flag}, and an open file")
    clean()
    install("2.4.0", "")
    with Locked(HOME / "help.txt"):
        install("2.4.1", flag)
    look("what Windows has on its list", waiting())
    install("2.4.1", flag)
    install("2.4.2", flag)
    look("what starts, and what is on record", (says(), records()[0][2]))
    look("in the folder", files_there())
    look("what Windows has on its list now", waiting())
    forget()
clean()
