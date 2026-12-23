"""The installer gate, pointed at real .msi files: install, compare what arrived, start, remove, look again.

    python gate_windows.py build                makes the packages (needs the C compiler of Visual Studio on the path)
    python gate_windows.py noise                what changes on this machine while nothing of ours happens
    python gate_windows.py try                  runs the gate on each package
    python gate_windows.py two                  only on two of them, for a machine whose drive takes minutes to list

gate() itself is the function from gate.py, unchanged. Only the two helpers that depend on the system are replaced here.
Run "try" inside a Windows container to see the packages on a machine that has nothing but Windows:

    docker run --rm -v C:\\larkspur-lab:C:\\larkspur-lab -v PYTHON:C:\\python:ro -v THIS_FOLDER:C:\\gate:ro
        mcr.microsoft.com/windows/servercore:ltsc2022 C:\\python\\python.exe C:\\gate\\gate_windows.py try
"""
import collections, hashlib, json, os, shutil, stat, subprocess, sys, time, winreg
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path += [str(HERE), *(str(folder / "ch07") for folder in HERE.parents)]
import gate as chapter
from gate import SUCCESS, gate

LAB, OURS = Path(r"C:\larkspur-lab"), "Program Files/Larkspur/"
LIST = LAB / "gate.json"
# Folders where Windows keeps its own books and logs. Everything that changes in them changes without us too.
WINDOWS_ITSELF = ("Windows/Installer/", "Windows/System32/config/", "Windows/System32/winevt/", "Windows/System32/LogFiles/",
                  "Windows/System32/wbem/", "Windows/System32/sru/", "Windows/System32/wdi/", "Windows/System32/SleepStudy/",
                  "Windows/System32/spp/", "Windows/ServiceProfiles/", "Windows/ServiceState/", "Windows/Prefetch/", "Windows/Logs/",
                  "Windows/Temp/", "Windows/SoftwareDistribution/", "Windows/appcompat/", "Windows/bootstat.dat", "Windows/servicing/",
                  "Windows/WindowsUpdate.log", "ProgramData/Microsoft/", "ProgramData/regid.", "ProgramData/USOShared/", "Config.Msi/",
                  "System Volume Information/", "Windows/WinSxS/", "larkspur-lab/")
everything = True                                            # with False, leave out the folders above


def contents(machine: Path) -> dict:
    """Every file on the drive, plus what an installer writes into the registry. Our files with their hash, others with
    size and time, because hashing a whole drive takes too long."""
    found, folders = dict(registry()), [str(machine)]
    start = len(str(machine).rstrip("\\")) + 1
    while folders:
        try:
            entries = list(os.scandir(folders.pop()))
        except OSError:
            continue
        for entry in entries:
            info, name = entry.stat(follow_symlinks=False), entry.path[start:].replace("\\", "/")
            if info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                continue
            if not everything and (name + "/").startswith(WINDOWS_ITSELF):
                continue
            if entry.is_dir(follow_symlinks=False):
                folders.append(entry.path)
            else:
                found[name] = (hashlib.sha256(Path(entry.path).read_bytes()).hexdigest() if name.startswith(OURS)
                               else f"{info.st_size} {info.st_mtime_ns}")
    return found


def registry():
    """Uninstall records, entries on the PATH, services, firewall rules, what starts at logon, and keys of companies."""
    machine = winreg.HKEY_LOCAL_MACHINE

    def names(key, values):
        try:
            with winreg.OpenKey(machine, key) as opened:
                count = winreg.QueryInfoKey(opened)[1 if values else 0]
                return [winreg.EnumValue(opened, n)[:2] if values else winreg.EnumKey(opened, n) for n in range(count)]
        except OSError:
            return []
    for key in names(r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", False):
        entry = dict(names(r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall" + "\\" + key, True))
        yield f"[installed] {entry.get('DisplayName', '')} {entry.get('DisplayVersion', '')} {key}", "yes"
    for name, value in names(r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment", True):
        for part in value.split(";") if name.lower() == "path" else ():
            yield f"[PATH] {part}", "yes"
    for name in names(r"SYSTEM\CurrentControlSet\Services", False):
        yield f"[service] {name}", "yes"
    for name in names("SOFTWARE", False):
        yield f"[HKLM\\SOFTWARE] {name}", "yes"
    for name, value in names(r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run", True):
        yield f"[starts at logon] {name}", str(value)
    for name, value in names(r"SYSTEM\CurrentControlSet\Services\SharedAccess\Parameters\FirewallPolicy\FirewallRules", True):
        yield f"[firewall] {name}", str(value)


def run(command: list) -> tuple:
    """No keyboard, no developer settings, and no waiting for ever."""
    windows = os.environ["SystemRoot"]
    clean = {"PATH": rf"{windows}\System32;{windows}", "SystemRoot": windows, "TEMP": rf"{windows}\Temp", "TMP": rf"{windows}\Temp"}
    try:
        done = subprocess.run(command, env=clean, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        return -1, "no end after 120 seconds"
    return done.returncode, (done.stdout + done.stderr).strip().split("\n")[-1] or f"(it said nothing; exit code {done.returncode:#x})"


chapter.contents, chapter.run = contents, run                # the only change to the chapter's program


def build():
    """Seven packages, each with the list that its build would have recorded."""
    from larkspur import compile_program, package, product_code
    source = LAB / "native"
    source.mkdir(parents=True, exist_ok=True)
    (source / "larkspur.c").write_text('#include <stdio.h>\nint main(void) { puts("larkspur 2.4.1"); return 0; }\n')
    for option in ("MD", "MT"):                              # with the C runtime in a library of its own, and linked in
        subprocess.run(["cl", "/nologo", f"/{option}", "/O2", f"/Felarkspur-{option}.exe", "larkspur.c"], cwd=source, check=True,
                       stdout=subprocess.DEVNULL)
    needs_runtime = source / "larkspur-MD.exe"
    good, old = compile_program("2.4.1"), compile_program("2.4.0")
    helper = r'reg.exe add HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Run /v Larkspur /d "larkspur.exe --sync" /f'
    made = {}
    for name, version, promised, packed, options in (
            ("the release", "2.4.1", good, good, {}),
            ("packed from a working folder", "2.4.1", good, good, {"more_files": {".env": "UPLOAD_TOKEN=not-a-real-one\n", "larkspur.pdb": "symbols\n"}}),
            ("a library that only we have", "2.4.1", needs_runtime, needs_runtime, {"numbers": "2.4.1.0"}),
            ("yesterday's files", "2.4.1", good, old, {"numbers": "2.4.1.0"}),
            ("a script that nobody undid", "2.4.1", good, good, {"actions": [("Helper", 3106, helper, 6000, "NOT REMOVE")]}),
            ("candidate", "2.5.0-rc.1", compile_program("2.5.0-rc.1"), compile_program("2.5.0-rc.1"), {}),
            ("final", "2.5.0", compile_program("2.5.0"), compile_program("2.5.0"), {})):
        file = package(version, program=packed, **options)
        number = version.split("-")[0]                       # a candidate and the final release share these three numbers
        expected = {OURS + "larkspur.exe": hashlib.sha256(promised.read_bytes()).hexdigest(),
                    **{OURS + n: hashlib.sha256((file.parent / n).read_bytes()).hexdigest() for n in ("help.txt", "settings.ini")},
                    f"[installed] Larkspur {number} {product_code(file)}": "yes", "[PATH] C:\\Program Files\\Larkspur\\": "yes",
                    "[HKLM\\SOFTWARE] Larkspur": "yes"}
        made[name] = str(file), expected, number
    LIST.write_text(json.dumps(made, indent=1))
    print("built", len(made), "packages")


def grouped(paths) -> str:
    """Count paths by their first three folders."""
    count = collections.Counter("/".join(p.split("/")[:-1][:3]) or p for p in paths)
    return ", ".join(f"{folder} {n}" for folder, n in count.most_common(14)) + (" ..." if len(count) > 14 else "")


def noise():
    began = time.monotonic()
    before = contents(Path("C:\\"))                          # everything is still True here
    print(f"{len(before):,} files and entries on this machine, listed in {time.monotonic() - began:.0f} s")
    time.sleep(20)
    after = contents(Path("C:\\"))
    changed = [p for p in after if before.get(p) != after[p]] + [p for p in before if p not in after]
    print(f"changed within {time.monotonic() - began:.0f} s although we did nothing: {len(changed)}: {grouped(changed)}")
    print("outside the folders that we leave out:", [p for p in changed if not p.startswith(WINDOWS_ITSELF)][:12])


def try_package(file: str, expected: dict, version: str) -> list:
    problems = gate(Path("C:\\"), expected, version, install=["msiexec", "/i", file, "/qn", "/norestart"],
                    start=[r"C:\Program Files\Larkspur\larkspur.exe"], remove=["msiexec", "/x", file, "/qn", "/norestart"])
    subprocess.run(["reg", "delete", r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Run", "/v", "Larkspur", "/f"], capture_output=True)
    return problems


def report(name: str, problems: list):
    lines = [p.replace("Program Files/Larkspur/", "") for p in problems] or ["nothing to report"]
    print(f"{name:30}" + f"\n{'':30}".join(lines[:9]) + (f"\n{'':30}and {len(lines) - 9} more" if len(lines) > 9 else ""), flush=True)


def try_packages():
    global everything
    packages = json.loads(LIST.read_text())
    print("\nthe release, with every file on the drive")
    problems = try_package(*packages["the release"])
    for kind in ("missing", "not on the list", "not the file we built", "start", "left behind", "not ours, and changed", "removing it"):
        lines = [p.split(": ", 1)[-1] for p in problems if p.startswith(kind)]
        print(f"{kind:24}{len(lines):>5}  {grouped(lines)}")
    everything = False
    print("\nwithout the folders that Windows writes to by itself")
    for name, (file, expected, version) in packages.items():
        if name not in ("candidate", "final"):
            report(name, try_package(file, expected, version))
    print("\na candidate and a final release that both call themselves 2.5.0")
    report("final, on a clean machine", try_package(*packages["final"]))
    run(["msiexec", "/i", packages["candidate"][0], "/qn", "/norestart"])
    report("final, where the candidate is", try_package(*packages["final"]))
    print("the program that is left:", run([r"C:\Program Files\Larkspur\larkspur.exe"]))
    run(["msiexec", "/x", packages["candidate"][0], "/qn", "/norestart"])


def two():
    """The release, and the package that needs a library which this machine may happen to have."""
    global everything
    packages, everything = json.loads(LIST.read_text()), False
    for name in ("the release", "a library that only we have"):
        began = time.monotonic()
        report(name, try_package(*packages[name]))
        print(f"{'':30}({time.monotonic() - began:.0f} s)", flush=True)


def runtimes():
    """Which parts of Microsoft's C and C++ runtime are already here, and does a program that needs them start?"""
    system = Path(os.environ["SystemRoot"], "System32")
    print("C runtime libraries in System32:", ", ".join(sorted(p.name for p in system.glob("*140*.dll"))) or "none",
          "| ucrtbase.dll:", (system / "ucrtbase.dll").exists())
    print("records with Visual C++ in the name:", len([n for n, _ in registry() if n.startswith("[installed]") and "Visual C++" in n]),
          "| all uninstall records:", len([n for n, _ in registry() if n.startswith("[installed]")]))
    for option in ("MD", "MT"):
        print(f"larkspur-{option}.exe:", run([LAB / "native" / f"larkspur-{option}.exe"]))


if __name__ == "__main__":
    for command in sys.argv[1:] or ["try"]:
        {"build": build, "noise": noise, "try": try_packages, "two": two, "runtimes": runtimes}[command]()
        sys.stdout.flush()
