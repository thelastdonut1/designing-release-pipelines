"""Try a finished installer on a machine that has never seen it, and list every reason not to publish it.

This file is made to be copied. It needs Python 3.11 or later and nothing else, and it was tried on Windows and Linux.
Right after the build, write down what it made, each file under the name it should get on a customer's machine:

    python gate.py list dist/larkspur "Program Files/Larkspur" built.json

Then, on a clean machine, call gate() from a short script of your own, with that list and the commands that install, start
and remove your program. setup_exe/gate_larkspur.py is such a script. If the gate reports something that isn't yours, find
out who did it. This prints what a clean machine changes by itself in ten minutes. (Windows starts on chores of its own two
minutes after it has started.)

    python gate.py watch 600

If it was the system, add the name to SKIP, and no more than that name, because an installer that writes into the system's
folders is a reason to stop.

It doesn't report empty folders, or a file of somebody else's that was replaced by one of the same size and time.
"""
import hashlib, json, os, re, stat, subprocess, sys, tempfile, time
from collections import Counter
from pathlib import Path

WINDOWS = os.name == "nt"
DRIVE = Path(os.environ["SystemDrive"] + "\\") if WINDOWS else Path("/")
HOME = Path.home().as_posix().removeprefix(DRIVE.as_posix()) + "/"               # reported as ~/, whoever runs the gate
SUCCESS = (0, 3010, 1641)                      # Windows Installer adds "restart needed" and "restart begun" to the usual 0
SKIP = (                                       # the system's own books, caches and logs, which change without us
    "Config.Msi/", "ProgramData/Microsoft/", "ProgramData/regid.", "ProgramData/USOPrivate/", "ProgramData/USOShared/",
    "System Volume Information/", "Windows/AppCompat/", "Windows/bootstat.dat", "Windows/INF/*.PNF",
    "Windows/INF/WmiApRpl/", "Windows/Installer/", "Windows/Logs/", "Windows/Microsoft.NET/", "Windows/Panther/",
    "Windows/Prefetch/", "Windows/ServiceProfiles/", "Windows/ServiceState/", "Windows/servicing/",
    "Windows/SoftwareDistribution/", "Windows/System32/config/", "Windows/System32/LogFiles/",
    "Windows/System32/MsDtc/Trace/", "Windows/System32/perfc*.dat", "Windows/System32/perfh*.dat",
    "Windows/System32/PerfStringBackup.", "Windows/System32/SleepStudy/", "Windows/System32/spp/", "Windows/System32/sru/",
    "Windows/System32/Tasks/Microsoft/Windows/", "Windows/System32/wbem/", "Windows/System32/wdi/",
    "Windows/System32/winevt/", "Windows/Tasks/SA.DAT", "Windows/Temp/", "Windows/WindowsUpdate.log", "Windows/WinSxS/",
    "~/AppData/Local/Microsoft/", "~/AppData/Local/Temp/", "~/NTUSER.DAT", r"[HKLM] SOFTWARE\Classes\Installer",
) if WINDOWS else (
    "dev/", "etc/ld.so.cache", "proc/", "run/", "sys/", "tmp/", "usr/lib/sysimage/", "var/cache/", "var/lib/apt/",
    "var/lib/dpkg/", "var/lib/rpm/", "var/log/", "var/tmp/", "~/.cache/")
SKIPPED = re.compile("|".join(re.escape(name).replace(r"\*", "[^/]*") for name in SKIP),          # Windows ignores upper and
                     re.IGNORECASE if WINDOWS else 0).match                                       # lower case, so we do too
KEPT = {"ALLUSERSPROFILE", "APPDATA", "COMMONPROGRAMFILES", "COMMONPROGRAMFILES(X86)", "COMMONPROGRAMW6432", "COMPUTERNAME", "COMSPEC",
        "HOME", "HOMEDRIVE", "HOMEPATH", "LANG", "LOCALAPPDATA", "NUMBER_OF_PROCESSORS", "OS", "PATHEXT", "PROCESSOR_ARCHITECTURE",
        "PROGRAMDATA", "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432", "PUBLIC", "SYSTEMDRIVE", "SYSTEMROOT", "TEMP", "TMP",
        "USER", "USERDOMAIN", "USERNAME", "USERPROFILE", "WINDIR"}                 # every machine has these settings


def gate(expected, version, install, start, remove, stays=(), machine=DRIVE) -> list:
    """Every reason not to publish this installer, or an empty list."""
    before = settled(machine)
    problems = [f"here before we began: {path}" for path in sorted(expected)
                if path in before]
    for command in install:                      # for an upgrade, the old versions first
        code, said = run(command)
        if code not in SUCCESS:
            problems.append(f"install: exit code {code}, {said[-1]}")
    there = contents(machine)
    for path in sorted(expected):
        if path not in there:
            problems.append(f"missing: {path}")
        elif expected[path] not in (None, fingerprint(machine, path)):
            problems.append(f"not the file we built: {path}")
    problems += [f"not on the list: {path}" for path in sorted(there)
                 if path not in before and path not in expected]
    code, said = run(start)
    if code != 0 or version not in re.split(r"[\s:,]+", " ".join(said)):
        problems.append(f"start: exit code {code}, {said[-1]}")
    code, said = run(remove)
    if code not in SUCCESS:
        problems.append(f"remove: exit code {code}, {said[-1]}")
    after = settled(machine)
    problems += [f"left behind: {path}" for path in sorted(after)
                 if path not in before and not path.startswith(stays)]
    problems += [f"not ours, and changed: {path}" for path in sorted(before)
                 if after.get(path) != before[path]]
    return problems


def run(command) -> tuple:
    """No keyboard, none of your own settings, and not for ever. Returns the exit code and the lines that it printed."""
    clean = {name: value for name, value in os.environ.items() if name.upper() in KEPT}
    system = os.environ.get("SystemRoot", "")
    clean["PATH"] = rf"{system}\System32;{system}" if WINDOWS else "/usr/sbin:/usr/bin:/sbin:/bin"
    with tempfile.TemporaryFile() as output:   # not a pipe, which a program left running in the background would hold open
        try:
            code = subprocess.run(command, env=clean, stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
                                  timeout=600).returncode
        except (OSError, subprocess.TimeoutExpired) as error:
            return "none", [str(error)]
        output.seek(0)
        said = output.read().decode(errors="replace").strip().splitlines()
    return hex(code) if code > 0xFFFF else code, said or ["it said nothing"]


def contents(machine: Path = DRIVE) -> dict:
    """Every file with its size and time, and on Windows what installers write into the registry."""
    root, found = str(machine).rstrip("\\/") + os.sep, {}
    folders = [root, root + r"ProgramData\Microsoft\Windows\Start Menu"]           # the second lies in a folder that we skip
    while folders:
        try:
            entries = list(os.scandir(folders.pop()))
        except OSError:
            continue                           # it isn't there, or not even an administrator may look
        for entry in entries:
            name, folder = entry.path[len(root):].replace("\\", "/"), entry.is_dir(follow_symlinks=False)
            if machine == DRIVE and name.startswith(HOME):
                name = "~/" + name[len(HOME):]
            if SKIPPED(name + "/" * folder) and "/Start Menu/" not in name:
                continue
            try:
                info = entry.stat(follow_symlinks=False)
            except OSError:
                continue                       # it has gone since
            if WINDOWS and info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                continue                       # another name for something that is listed elsewhere
            elif folder:
                folders.append(entry.path)
            elif stat.S_ISLNK(info.st_mode):
                found[name] = os.readlink(entry.path)
            elif stat.S_ISREG(info.st_mode):
                found[name] = info.st_size, info.st_mtime_ns
    for name, count in Counter(registry() if WINDOWS and machine == DRIVE else ()).items():
        if not SKIPPED(name):
            found.update({name + " (again)" * n: "" for n in range(count)})
    return found


def registry():
    """The list of installed programs, the entries on the PATH, what starts at logon, the firewall's rules, and the names of
    services, of file types and of the keys that companies have. For the whole machine (HKLM) and for this user (HKCU)."""
    import winreg

    def look(hive, key, values=False):
        try:
            with winreg.OpenKey(getattr(winreg, hive), key) as opened:
                count = winreg.QueryInfoKey(opened)[1 if values else 0]
                return [winreg.EnumValue(opened, n)[:2] if values else winreg.EnumKey(opened, n) for n in range(count)]
        except OSError:
            return []

    for hive, short, environment in (("HKEY_LOCAL_MACHINE", "HKLM", r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
                                     ("HKEY_CURRENT_USER", "HKCU", "Environment")):
        for name, value in look(hive, environment, values=True):
            yield from (f"[PATH, {short}] {part}" for part in value.split(";") if part and name.lower() == "path")
        for software in ("SOFTWARE", r"SOFTWARE\WOW6432Node"):                      # the second is for 32-bit installers
            for key in look(hive, rf"{software}\Microsoft\Windows\CurrentVersion\Uninstall"):
                entry = dict(look(hive, rf"{software}\Microsoft\Windows\CurrentVersion\Uninstall\{key}", values=True))
                yield f"[installed, {short}] {entry.get('DisplayName', key)} {entry.get('DisplayVersion', '')}".rstrip()
            for name, _ in look(hive, rf"{software}\Microsoft\Windows\CurrentVersion\Run", values=True):
                yield f"[starts at logon, {short}] {name}"
        for parent in ("SOFTWARE", r"SOFTWARE\WOW6432Node", r"SOFTWARE\Classes", r"SYSTEM\CurrentControlSet\Services"):
            yield from (rf"[{short}] {parent}\{key}" for key in look(hive, parent))
    for _, rule in look("HKEY_LOCAL_MACHINE", r"SYSTEM\CurrentControlSet\Services\SharedAccess\Parameters\FirewallPolicy\FirewallRules", True):
        yield "[firewall] " + "".join(re.findall(r"\|Name=([^|]*)", rule))


def fingerprint(machine: Path, path: str) -> str:
    """The SHA-256 of a file or the target of a link. An entry in the registry has only its name."""
    if path.startswith("["):
        return ""
    file = Path.home() / path[2:] if path.startswith("~/") else machine / path
    try:
        return f"-> {os.readlink(file)}" if file.is_symlink() else hashlib.sha256(file.read_bytes()).hexdigest()
    except OSError as error:
        return str(error)


def settled(machine: Path) -> dict:
    """Windows lets us in before it has finished its own start, and some uninstallers start a copy of themselves and return
    at once. So look until two looks agree, 20 times at most."""
    now = contents(machine)
    for _ in range(20):
        time.sleep(2)
        last, now = now, contents(machine)
        if last == now:
            break
    return now


def watch(seconds: float):
    """Print what the machine changes by itself, while no installer is running."""
    began, last = time.time(), settled(DRIVE)
    print(f"{len(last)} files and entries. What changes from now on?")
    while time.time() - began < seconds:
        time.sleep(2)
        now = contents()
        for name in sorted(now.keys() | last.keys()):
            if now.get(name) != last.get(name):
                print(f"{time.time() - began:5.0f} s  {name}")
        last = now


def built(folder: Path, home: str) -> dict:
    """What the build made: {name on the customer's machine: SHA-256}."""
    files = sorted(file for file in folder.rglob("*") if file.is_file())
    return {f"{home}/{file.relative_to(folder).as_posix()}": hashlib.sha256(file.read_bytes()).hexdigest() for file in files}


if __name__ == "__main__":
    if sys.argv[1:2] == ["list"] and len(sys.argv) == 5:
        files = built(Path(sys.argv[2]), sys.argv[3].strip("/\\").replace("\\", "/"))
        Path(sys.argv[4]).write_text(json.dumps(files, indent=1), encoding="utf-8")
        print(f"{len(files)} files in {sys.argv[4]}")
        sys.exit(not files)                    # an empty list means a wrong folder
    elif sys.argv[1:2] == ["watch"] and len(sys.argv) == 3:
        watch(float(sys.argv[2]))
    else:
        print(__doc__)
