"""Build a small Python program with PyInstaller: twice, with and without the two settings that its manual advises, and look inside.

    python try_pyinstaller.py build FOLDER         builds everything below FOLDER, where another job can compare it
    python try_pyinstaller.py compare ONE OTHER    the same files from two machines
    python try_pyinstaller.py version FOLDER       what Windows says about the .exe
    python try_pyinstaller.py kill FOLDER          what a one-file program leaves behind
    python try_pyinstaller.py inside FOLDER        what somebody can see from outside
    python try_pyinstaller.py path FOLDER          which files come from where, with this machine's PATH and with a short one
"""
import ast, collections, hashlib, os, platform, shutil, subprocess, sys, tempfile, time, zipfile
from pathlib import Path
from where_they_differ import differences

APP = Path(__file__).parent / "app"
COMMIT_TIME = "1700000000"
SETTINGS = {"defaults": {}, "seed": {"PYTHONHASHSEED": "0"}, "time": {"SOURCE_DATE_EPOCH": COMMIT_TIME},
            "seed and time": {"PYTHONHASHSEED": "0", "SOURCE_DATE_EPOCH": COMMIT_TIME}}
KINDS = {"folder": "--onedir", "file": "--onefile"}


def pyinstaller(where: Path, kind: str, name="larkspur", more=(), **settings) -> Path:
    """Build in a folder of its own, from a copy of the source, without anything from an earlier build."""
    shutil.rmtree(where, ignore_errors=True)
    where.mkdir(parents=True)
    shutil.copy(APP / "larkspur.py", where)
    subprocess.run([sys.executable, "-m", "PyInstaller", KINDS[kind], "--name", name, "--clean", "--noconfirm", "--log-level", "ERROR", *more, "larkspur.py"],
                   cwd=where, env={**os.environ, **settings}, check=True)
    return where / "dist" / (name if kind == "folder" else f"{name}.exe")


def listing(built: Path) -> dict:
    files = [built] if built.is_file() else sorted(p for p in built.rglob("*") if p.is_file())
    return {(p.name if built.is_file() else p.relative_to(built).as_posix()): p for p in files}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def zip_differs(one: Path, other: Path) -> str:
    a, b = zipfile.ZipFile(one), zipfile.ZipFile(other)
    changed = [n for n in a.namelist() if n in b.namelist() and a.read(n) != b.read(n)]
    return (f"the same names: {sorted(a.namelist()) == sorted(b.namelist())}, in the same order: {a.namelist() == b.namelist()}, "
            f"{len(changed)} with other content {changed[:4]}, the same dates: {[i.date_time for i in a.infolist()][:1] == [i.date_time for i in b.infolist()][:1]}")


def report(label: str, one: Path, other: Path):
    a, b = listing(one), listing(other)
    changed = [n for n in a if n in b and sha(a[n]) != sha(b[n])]
    odd = sorted(set(a) ^ set(b))
    print(f"\n{label}: {len(a)} files, " + ("all the same" if not changed and not odd else f"{len(changed)} differ" + (f", only in one of them: {odd}" if odd else "")))
    for name in changed[:12]:
        print(f"    {name}  ({a[name].stat().st_size:,} bytes)")
        if name.endswith(".exe"):
            for what, number in differences(a[name].read_bytes(), b[name].read_bytes()).items():
                print(f"        {number:10,}  {what}")
        elif name.endswith(".zip"):
            print("       ", zip_differs(a[name], b[name]))


def build(root: Path):
    print(platform.platform(), "| Python", platform.python_version(), "| PyInstaller",
          subprocess.run([sys.executable, "-m", "PyInstaller", "--version"], capture_output=True, text=True).stdout.strip())
    for kind in KINDS:
        for words, settings in SETTINGS.items():
            made = []
            for who in ("ana", "ben"):
                made.append(pyinstaller(Path(tempfile.gettempdir(), "larkspur", who), kind, **settings))
                keep = root / kind / words.replace(" ", "-") / who
                shutil.rmtree(keep, ignore_errors=True)
                shutil.copytree(made[-1], keep) if made[-1].is_dir() else (keep.mkdir(parents=True), shutil.copy(made[-1], keep))
                if who == "ana":
                    shutil.copytree(made[-1].parent, Path(tempfile.gettempdir(), "larkspur-first"), dirs_exist_ok=True)
                time.sleep(2)
            report(f"## one {kind}, {words}: two folders on one machine", root / kind / words.replace(" ", "-") / "ana", root / kind / words.replace(" ", "-") / "ben")
    first = pyinstaller(Path(tempfile.gettempdir(), "larkspur", "ana"), "folder", **SETTINGS["seed and time"])
    print("\nthe program says:", subprocess.run([first / "larkspur.exe"], capture_output=True, text=True).stdout.strip())


def compare(one: Path, other: Path):
    for kind in KINDS:
        for words in SETTINGS:
            part = Path(kind, words.replace(" ", "-"), "ana")
            report(f"## one {kind}, {words}: {one.name} and {other.name}", one / part, other / part)


def ask_windows(program: Path) -> str:
    shell = (f"$v = (Get-Item '{program}').VersionInfo; "
             "'FileVersion \"{0}\", ProductVersion \"{1}\", numbers {2}, product \"{3}\"' -f $v.FileVersion, $v.ProductVersion, $v.FileVersionRaw, $v.ProductName")
    return subprocess.run(["powershell", "-NoProfile", "-Command", shell], capture_output=True, text=True).stdout.strip()


def version(root: Path):
    here = Path(tempfile.gettempdir(), "larkspur-version")
    plain = pyinstaller(here / "plain", "file")
    print("nobody says anything:   ", ask_windows(plain), "| read with exe_version.py:", subprocess.run([sys.executable, "exe_version.py", plain], capture_output=True, text=True).stderr.strip().split("\n")[-1])
    print("--version-file:         ", ask_windows(pyinstaller(here / "given", "file", more=("--version-file", str(APP / "version.txt")))))
    print("one folder, the same:   ", ask_windows(pyinstaller(here / "folder", "folder", more=("--version-file", str(APP / "version.txt"))) / "larkspur.exe"))
    tool = Path(sys.executable).with_name("pyi-set_version.exe")
    tool = tool if tool.exists() else Path(sys.executable).parent / "Scripts" / "pyi-set_version.exe"
    done = subprocess.run([tool, APP / "version.txt", plain], capture_output=True, text=True)
    print(f"pyi-set_version, later:  {ask_windows(plain)} (exit code {done.returncode}; it still runs: "
          f"{subprocess.run([plain], capture_output=True, text=True).stdout.strip()!r})")
    print("python312.dll beside it:", ask_windows(next((here / "folder" / "dist").rglob("python3*.dll"))))


def unpacked() -> dict:
    """The temporary folders of one-file programs, with the number of files and the size of each."""
    folders = [p for p in Path(tempfile.gettempdir()).glob("_MEI*") if p.is_dir()]
    return {p.name: f"{sum(1 for f in p.rglob('*') if f.is_file())} files, {sum(f.stat().st_size for f in p.rglob('*') if f.is_file()) / 1e6:.0f} MB" for p in folders}


def processes() -> list:
    rows = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_Process -Filter \"Name='larkspur.exe'\" | "
                           "ForEach-Object { \"$($_.ProcessId) $($_.ParentProcessId)\" }"], capture_output=True, text=True).stdout.split("\n")
    return [tuple(map(int, row.split())) for row in rows if row.strip()]


def kill(root: Path):
    program = pyinstaller(Path(tempfile.gettempdir(), "larkspur-kill"), "file")
    print(f"the program is one file of {program.stat().st_size / 1e6:.0f} MB; unpacked folders before: {unpacked()}")
    subprocess.run([program], check=True, capture_output=True)
    print("it ran to its end:", unpacked() or "nothing left")
    for what in ("both processes", "only the first process", "only the second process"):
        first = subprocess.Popen([program, "wait"], stdout=subprocess.DEVNULL, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
        for _ in range(100):
            family = processes()
            if len(family) == 2:
                break
            time.sleep(0.2)
        time.sleep(1)
        second = next(pid for pid, parent in family if pid != first.pid)
        print(f"\nrunning: {len(family)} processes, {unpacked()}")
        target = {"both processes": [first.pid, second], "only the first process": [first.pid], "only the second process": [second]}[what]
        subprocess.run(["taskkill", "/f", *[word for pid in target for word in ("/pid", str(pid))]], capture_output=True)
        time.sleep(4)
        print(f"{what} killed: still running {len(processes())}; left: {unpacked() or 'nothing'}")
        subprocess.run(["taskkill", "/f", "/im", "larkspur.exe"], capture_output=True)
        time.sleep(2)
    subprocess.run([program], check=True, capture_output=True)
    print("\nit runs once more to its end; left:", unpacked() or "nothing")


def sources(where: Path, name="larkspur") -> dict:
    """{file in the bundle: file that PyInstaller took}, from the notes that it leaves in its build folder."""
    notes = ast.literal_eval((where / "build" / name / "COLLECT-00.toc").read_text(encoding="utf-8"))
    return {row[0]: row[1] for part in notes if isinstance(part, list) for row in part if isinstance(row, tuple) and len(row) == 3 and row[2] in ("BINARY", "EXTENSION", "DATA")}


def path(root: Path):
    here = Path(tempfile.gettempdir(), "larkspur-path")
    windows = os.environ["SystemRoot"]
    short = ";".join([str(Path(sys.executable).parent), windows + r"\System32", windows])
    seen = {}
    for label, value in (("the machine's PATH", os.environ["PATH"]), ("a short PATH", short)):
        built = pyinstaller(here / label.replace(" ", "-").replace("'", ""), "folder", PATH=value, **SETTINGS["seed and time"])
        taken = sources(built.parent.parent)
        folders = collections.Counter(str(Path(source).parent) for source in taken.values())
        seen[label] = listing(built)
        print(f"\n{label} ({value.count(';') + 1} folders): {len(seen[label])} files, {sum(p.stat().st_size for p in seen[label].values()) / 1e6:.1f} MB, taken from:")
        for folder, number in folders.most_common():
            print(f"    {number:3}  {folder}")
        print("    it says:", subprocess.run([built / "larkspur.exe"], capture_output=True, text=True).stdout.strip())
    one, other = seen.values()
    print("\nonly with the machine's PATH:", len(set(one) - set(other)), "files, such as", sorted(set(one) - set(other), key=lambda n: ("api-ms" in n, n))[:3])
    print("in both, with other bytes:", [n for n in one if n in other and sha(one[n]) != sha(other[n])] or "none")
    print("ucrtbase.dll:", ask_windows(one["_internal/ucrtbase.dll"]) if "_internal/ucrtbase.dll" in one else "not there")


def inside(root: Path):
    here = Path(tempfile.gettempdir(), "larkspur-inside")
    folder, file = pyinstaller(here / "folder", "folder"), pyinstaller(here / "file", "file")
    names = listing(folder)
    print(f"one folder: {len(names)} files, {sum(p.stat().st_size for p in names.values()) / 1e6:.0f} MB")
    print("   ", "\n    ".join(n for n in names if "api-ms-win" not in n))
    print("    and", sum("api-ms-win" in n for n in names), "files called api-ms-win-...")
    print("folders with a package's name and version (dist-info):", [n for n in names if "dist-info" in n] or "none")
    for word in ("urllib3", "requests", "certifi", "PIL", "webp"):
        found = [n for n, p in names.items() if word.encode() in p.read_bytes()]
        print(f"the word {word}: in the file names: {any(word.lower() in n.lower() for n in names)}; in the bytes of: {found}; in the one-file program: {word.encode() in file.read_bytes()}")
    for number in ("2.8.1", "2.34.2"):
        print(f"the version {number} of a library as plain text: in {[n for n, p in names.items() if number.encode() in p.read_bytes()] or 'no file'}")
    viewer = Path(sys.executable).parent / "Scripts" / "pyi-archive_viewer.exe"
    shown = subprocess.run([viewer, "-l", "-r", "-b", file], capture_output=True, text=True).stdout
    lines = [line.strip() for line in shown.splitlines()]
    print(f"\npyi-archive_viewer -l -r -b larkspur.exe: {len(lines)} lines, urllib3 in {sum(line.startswith('urllib3') for line in lines)} of them, webp: {[x for x in lines if 'webp' in x.lower()]}")
    print("\npython inside_pyinstaller.py larkspur.exe")
    print(subprocess.run([sys.executable, Path(__file__).with_name("inside_pyinstaller.py"), file], capture_output=True, text=True).stdout)
    seven = subprocess.run(["7z", "l", file], capture_output=True, text=True)
    print("7-Zip:", [line for line in seven.stdout.splitlines() if line.startswith(("Type", "ERROR", "Errors", "Open"))], "exit code", seven.returncode,
          "| names it knows:", [line.split()[-1] for line in seven.stdout.splitlines() if ".pyd" in line or "PYZ" in line] or "nothing of ours")


if __name__ == "__main__":
    globals()[sys.argv[1]](*(Path(a).resolve() for a in sys.argv[2:]))
