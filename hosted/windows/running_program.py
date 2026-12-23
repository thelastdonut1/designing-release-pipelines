"""What Windows lets you do to a program's file while the program is running, and what the Restart Manager says about it.

    python running_program.py [folder ...]        a folder on each drive that you want to try
"""
import ctypes, os, shutil, subprocess, sys, time
from ctypes import wintypes
from pathlib import Path
from larkspur import DIARY, LAB, compile_program

kernel = ctypes.WinDLL("kernel32", use_last_error=True)
restart = ctypes.WinDLL("rstrtmgr")


def attempt(what: str, action, expected: str):
    """Do something and compare: "works", or the number of the Windows error."""
    try:
        action()
        happened, text = "works", ""
    except OSError as error:
        happened, text = f"error {error.winerror}", f"  ({error.strerror})"
    print(f"{'as expected' if happened == expected else 'SURPRISE   '} {what:58}{happened}{text}" + ("" if happened == expected else f"   expected {expected}"))


def file_system(folder: Path) -> str:
    name = ctypes.create_unicode_buffer(32)
    kernel.GetVolumeInformationW(folder.drive + "\\", None, 0, None, None, None, name, 32)
    return name.value


def ask(function: str, *arguments, failure=0):
    """Call Windows directly, because Python's open() doesn't pass on the number of the Windows error."""
    result = getattr(kernel, function)(*arguments)
    if result == failure:
        raise ctypes.WinError(ctypes.get_last_error())
    return result


def write_into(path: Path):
    GENERIC_WRITE, SHARE_EVERYTHING, OPEN_EXISTING = 0x40000000, 7, 3
    kernel.CloseHandle(ask("CreateFileW", str(path), GENERIC_WRITE, SHARE_EVERYTHING, None, OPEN_EXISTING, 0, None, failure=-1))


def copy_over(source: Path, target: Path):
    ask("CopyFileW", str(source), str(target), False)


def delete_at_restart(path: Path):
    ask("MoveFileExW", str(path), None, 4)                                               # MOVEFILE_DELAY_UNTIL_REBOOT


def start(program: Path, mode: str) -> subprocess.Popen:
    flags = subprocess.CREATE_NEW_CONSOLE if mode == "console" else subprocess.DETACHED_PROCESS
    running = subprocess.Popen([program, mode], creationflags=flags)
    time.sleep(3)
    return running


def says(program: Path) -> str:
    return subprocess.run([program], capture_output=True, text=True).stdout.strip()


# ---- the Restart Manager -----------------------------------------------------------------------------------------------
class UniqueProcess(ctypes.Structure):
    _fields_ = [("process", wintypes.DWORD), ("started", wintypes.FILETIME)]


class ProcessInfo(ctypes.Structure):
    _fields_ = [("unique", UniqueProcess), ("name", wintypes.WCHAR * 256), ("service", wintypes.WCHAR * 64),
                ("kind", ctypes.c_int), ("status", wintypes.ULONG), ("session", wintypes.DWORD), ("restartable", wintypes.BOOL)]


KINDS = {0: "unknown", 1: "program with a window", 2: "program with other windows", 3: "service", 4: "Explorer", 5: "console program",
         1000: "critical process"}
REASONS = {0: "none", 1: "no permission", 2: "other session", 4: "critical process", 8: "critical service", 16: "it is us"}


class Session:
    """Ask who holds a file, and have them closed and started again."""

    def __init__(self, *files: Path):
        self.handle, key = wintypes.DWORD(), ctypes.create_unicode_buffer(33)
        self.call("RmStartSession", ctypes.byref(self.handle), 0, key)
        names = (wintypes.LPCWSTR * len(files))(*map(str, files))
        self.call("RmRegisterResources", self.handle, len(files), names, 0, None, 0, None)

    @staticmethod
    def call(function, *arguments):
        code = getattr(restart, function)(*arguments)
        if code:
            raise ctypes.WinError(code)

    def holders(self) -> tuple[list, str]:
        needed, room, reasons = wintypes.UINT(), wintypes.UINT(8), wintypes.DWORD()
        found = (ProcessInfo * 8)()
        self.call("RmGetList", self.handle, ctypes.byref(needed), ctypes.byref(room), found, ctypes.byref(reasons))
        return [(p.unique.process, p.name, KINDS.get(p.kind, p.kind), "can be started again" if p.restartable else "won't be started again")
                for p in found[:room.value]], REASONS.get(reasons.value, hex(reasons.value))

    def close_them(self):
        self.call("RmShutdown", self.handle, 0, None)

    def start_them_again(self):
        self.call("RmRestart", self.handle, 0, None)

    def end(self):
        self.call("RmEndSession", self.handle)


if __name__ == "__main__":
    LAB.mkdir(exist_ok=True)
    old, new = compile_program("2.4.0"), compile_program("2.4.1")
    for folder in map(Path, sys.argv[1:] or [LAB / "running"]):
        print(f"\n## {folder.drive} ({file_system(folder)})")
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
        program, spare, aside = folder / "larkspur.exe", folder / "new.exe", folder / "larkspur.exe.old"
        shutil.copy(old, program), shutil.copy(new, spare)
        running = start(program, "window")
        attempt("write into the running program's file", lambda: write_into(program), "error 32")
        attempt("copy the new version over it", lambda: copy_over(spare, program), "error 32")
        attempt("delete it", program.unlink, "error 5")
        attempt("rename the new version over it", lambda: os.replace(spare, program), "error 5")
        attempt("rename the running program itself", lambda: os.rename(program, aside), "works")
        attempt("give its old name to the new version", lambda: os.rename(spare, program), "works")
        print(f"            started now: {says(program)}; the old one is still running: {running.poll() is None}")
        attempt("delete the renamed file, still running", aside.unlink, "error 5")
        attempt("ask for its deletion at the next restart", lambda: delete_at_restart(aside), "works")
        running.kill(), running.wait()
        time.sleep(1)
        attempt("delete it once the program has ended", aside.unlink, "works")
        data = folder / "settings.ini"
        data.write_text("theme=dark")
        with open(data):
            attempt("rename a data file that a program has open", lambda: os.rename(data, folder / "settings.old"), "error 32")

    print("\n## What the Restart Manager says, and does")
    for mode in ("window", "register", "console"):
        DIARY.unlink(missing_ok=True)
        running = start(program, mode)
        session = Session(program)
        print(f"started as {mode}, process {running.pid}; holders, and reasons to restart the computer:", session.holders())
        try:
            session.close_them()
            print("   closed; the program ended with", f"{running.wait(20):#x}")
            session.start_them_again()
            time.sleep(4)
        except (OSError, subprocess.TimeoutExpired) as error:
            print("   ", error)
        session.end()
        print("   diary:", " / ".join(DIARY.read_text().split("\n")[:-1]))
        subprocess.run(["taskkill", "/F", "/IM", "larkspur.exe"], capture_output=True)
        time.sleep(1)
