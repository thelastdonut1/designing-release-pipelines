r"""Is your own Windows installer safe to interrupt? Kill it at many moments of an upgrade, and compare the machine each time.

    python kill_installer.py settings.json

Run it as an administrator, and only on a machine that you can throw away. Close the program first. settings.json says what to do:

    {
      "old":    "C:\\in\\larkspur-2.4.0-setup.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART",
      "new":    "C:\\in\\larkspur-2.4.1-setup.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART",
      "remove": "\"C:\\Program Files\\Larkspur\\unins000.exe\" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART",
      "start":  "\"C:\\Program Files\\Larkspur\\larkspur.exe\"",
      "folder": "C:\\Program Files\\Larkspur",
      "name":   "Larkspur",
      "ignore": ["unins*", "*.tmp"],
      "kills":  40
    }

"name" is how the entry in Windows' list of installed programs begins. "ignore" names files that differ after every
installation. First we watch the upgrade, to learn when it makes its first change and its last. The kills are spread
evenly between the two. A kill ends the installer with everything that it has started, and nothing gets to clean up.

It's for a setup.exe. An .msi is installed by a service of Windows, which isn't among the processes that we start and kill.

If each version has a folder of its own, as with larkspur.iss, "a mixture" of files is all right. What counts is what the
program says, and it has to be started the way the customer does it, through the shortcut:

      "start":  "powershell -NoProfile -Command \"& (New-Object -ComObject WScript.Shell).CreateShortcut('C:\\ProgramData\\Microsoft\\Windows\\Start Menu\\Programs\\Larkspur.lnk').TargetPath\"",
"""
import collections, contextlib, ctypes, fnmatch, hashlib, json, os, shutil, subprocess, sys, time, winreg
from ctypes import wintypes
from pathlib import Path

kernel = ctypes.WinDLL("kernel32", use_last_error=True)
kernel.CreateJobObjectW.restype = wintypes.HANDLE
kernel.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
kernel.TerminateJobObject.argtypes = (wintypes.HANDLE, wintypes.UINT)
kernel.QueryInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p)
UNINSTALL = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"


class Installation:
    """A running installer. A job object holds the process and all its children, and can end them all at once."""

    def __init__(self, command: str):
        self.job = kernel.CreateJobObjectW(None, None)
        self.process = subprocess.Popen(command)
        kernel.AssignProcessToJobObject(self.job, int(self.process._handle))
        self.began = time.perf_counter()

    def running(self) -> bool:
        counts = (wintypes.DWORD * 12)()                         # number 10 is the number of processes that are alive
        kernel.QueryInformationJobObject(self.job, 1, counts, ctypes.sizeof(counts), None)
        return counts[10] > 0

    def seconds(self) -> float:
        return time.perf_counter() - self.began

    def kill(self):
        kernel.TerminateJobObject(self.job, 99)
        while self.running():
            time.sleep(0.02)
        time.sleep(0.2)


def finish(command: str) -> int:
    installation = Installation(command)
    code = installation.process.wait(600)
    while installation.running():                                # some come back before their children are done
        time.sleep(0.05)
    return code


def versions(name: str) -> str:
    """What Windows' list of installed programs says."""
    found = set()
    for root, view in ((winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_64KEY), (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_32KEY),
                       (winreg.HKEY_CURRENT_USER, 0)):
        with contextlib.suppress(FileNotFoundError):             # a user who has installed nothing for himself has no such list
            with winreg.OpenKey(root, UNINSTALL, 0, winreg.KEY_READ | view) as keys:
                for n in range(winreg.QueryInfoKey(keys)[0]):
                    with contextlib.suppress(OSError):           # an entry without a name, or one that has just gone
                        with winreg.OpenKey(keys, winreg.EnumKey(keys, n)) as key:
                            if winreg.QueryValueEx(key, "DisplayName")[0].startswith(name):
                                found.add(winreg.QueryValueEx(key, "DisplayVersion")[0])
    return ", ".join(sorted(found)) or "nothing"


def contents(folder: Path, ignore: list) -> dict:
    names = {p.relative_to(folder).as_posix(): p for p in folder.rglob("*") if p.is_file()}
    return {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in sorted(names.items())
            if not any(fnmatch.fnmatch(path.name, pattern) for pattern in ignore)}


def sizes(folder: Path) -> list:
    """The folder's own list, read without opening a file, so that we don't get in the installer's way."""
    found, folders = [], [folder]
    while folders:
        try:
            for entry in os.scandir(folders.pop()):
                folders += [entry.path] if entry.is_dir() else []
                found.append((entry.path, entry.stat().st_size, entry.stat().st_mtime_ns))
        except OSError:
            pass
    return sorted(found)


def main(settings: dict):
    folder, ignore, kills = Path(settings["folder"]), settings["ignore"], settings["kills"]

    def says() -> str:
        try:
            done = subprocess.run(settings["start"], capture_output=True, text=True, timeout=60)
            return (done.stdout.strip() or done.stderr.strip() or f"no words, exit code {done.returncode}").split("\n")[-1]
        except (OSError, subprocess.TimeoutExpired) as error:
            return f"doesn't start: {error}"

    def back_to_old():
        try:
            finish(settings["remove"])                           # some installers refuse to go back to an older version
        except OSError:
            pass                                                 # the first time, there's nothing to remove
        shutil.rmtree(folder, ignore_errors=True)
        code = finish(settings["old"])
        if code:
            raise SystemExit(f"the old installer returned {code}")

    back_to_old()
    old, was = contents(folder, ignore), (sizes(folder), versions(settings["name"]))
    print(f"before: {len(old)} files, on the list as {was[1]}, says: {says()}")
    watched, first, last = Installation(settings["new"]), None, 0.0
    while watched.running():
        now = sizes(folder), versions(settings["name"])
        if now != was:
            first, last, was = first or watched.seconds(), watched.seconds(), now
        time.sleep(0.002)
    new = contents(folder, ignore)
    print(f"after:  {len(new)} files, on the list as {was[1]}, says: {says()}")
    if first is None:
        raise SystemExit("The upgrade changed nothing in that folder.")
    print(f"first change after {first:.2f} s, last change after {last:.2f} s\n")

    count = collections.Counter()
    for n in range(kills):
        back_to_old()
        moment = first + (last - first) * (n + 0.5) / kills
        installation = Installation(settings["new"])
        time.sleep(max(0, moment - installation.seconds()))
        installation.kill()
        found = contents(folder, ignore)
        kind = {str(old): "all old", str(new): "all new"}.get(str(found), "a mixture")
        neither = [name for name in found if found[name] not in (old.get(name), new.get(name))]
        line = f"{kind}, on the list as {versions(settings['name'])}, says: {says()}"
        code = finish(settings["new"])
        repaired = "whole" if contents(folder, ignore) == new else f"NOT whole (exit code {code})"
        count[line] += 1
        count[f"after running it again: {repaired}"] += 1
        strange = f"; neither old nor new: {', '.join(neither)}" if neither else ""
        print(f"{moment:6.2f} s  {line}{strange}; run again: {repaired}", flush=True)
    print()
    for text, number in sorted(count.items(), key=lambda pair: -pair[1]):
        print(f"{number:4} of {kills}  {text}")


if __name__ == "__main__":
    main(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
