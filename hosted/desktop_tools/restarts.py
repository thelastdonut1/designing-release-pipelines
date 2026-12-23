"""A very silent Inno Setup installer that needs a restart, with and without /NORESTART. The manual says that it restarts the machine without asking.

We tried it twice, and both times the machine was gone and its log with it. So this script first gives up the right to restart Windows. Whatever it
starts doesn't have the right either, and we can read in the installer's log what it wanted to do.
"""
import ctypes, re, subprocess
from ctypes import wintypes
from answers import check, look
from inno import compiler_version, log_of, setup, silently
from larkspur import HOME, LAB, clean, records, says
from processes import Locked, kernel, run


def give_up(name: str):
    """Take a right away from this process, for good, and so from all processes that it starts."""
    rights = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    rights.OpenProcessToken.argtypes = (wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE))
    rights.LookupPrivilegeValueW.argtypes = (wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_void_p)
    rights.AdjustTokenPrivileges.argtypes = (wintypes.HANDLE, wintypes.BOOL, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, ctypes.c_void_p)
    token, number = wintypes.HANDLE(), (wintypes.DWORD * 2)()
    done = (rights.OpenProcessToken(kernel.GetCurrentProcess(), 0x28, ctypes.byref(token))         # 0x20 change, 0x8 look
            and rights.LookupPrivilegeValueW(None, name, number)
            and rights.AdjustTokenPrivileges(token, False, (wintypes.DWORD * 4)(1, *number, 4), 0, None, None))         # 4: remove it
    if not done or ctypes.get_last_error():
        raise ctypes.WinError(ctypes.get_last_error())


give_up("SeShutdownPrivilege")
mine = subprocess.run(["whoami", "/priv"], capture_output=True, text=True).stdout
if "SeShutdownPrivilege" in mine:                              # don't go on: the machine would be gone again
    raise SystemExit(mine)

LAB.mkdir(exist_ok=True)
print(compiler_version())
later = setup("2.4.1", flags_of={"help.txt": "restartreplace"})
for words, restarts in (("/VERYSILENT /SUPPRESSMSGBOXES /NORESTART", False), ("/VERYSILENT /SUPPRESSMSGBOXES", True),
                        ("/VERYSILENT /SUPPRESSMSGBOXES /RESTARTEXITCODE=3010", True)):
    clean()
    assert run(silently(setup("2.4.0"))) == 0
    with Locked(HOME / "help.txt"):
        code = run(silently(later, silent=words), 30)
    log = [line[26:].strip() for line in log_of(later).splitlines() if re.search(r"[Rr]estart|exit code", line)]
    check(f"{words}: it tries to restart Windows", restarts, "Restarting Windows." in log)
    look("  exit code", code)
    look("  afterwards", (records()[0][2], says()))
    for line in log:
        print("            log:", line)
    subprocess.run(["reg", "delete", r"HKLM\SYSTEM\CurrentControlSet\Control\Session Manager", "/v", "PendingFileRenameOperations", "/f"], capture_output=True)
