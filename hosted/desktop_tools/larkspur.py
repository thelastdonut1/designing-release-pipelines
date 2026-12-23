"""Larkspur, a made-up program to try installer tools on, and an exact look at what a machine has of it. Windows only.

Version 2.4.1 of the program calls something that only the library of 2.4.1 has, so a mixture of the two doesn't start.
"""
import hashlib, os, random, shutil, subprocess, winreg
from pathlib import Path

LAB = Path(r"C:\larkspur-lab")                                 # everything we make, except what gets installed
HOME = Path(os.environ["ProgramW6432"], "Larkspur")            # where the installers put it
DIARY = LAB / "diary.log"                                      # the program notes when it's started and told to close
UNINSTALL = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"
MENUS = {"all users": Path(os.environ["ProgramData"], r"Microsoft\Windows\Start Menu\Programs"),
         "one user": Path(os.environ["APPDATA"], r"Microsoft\Windows\Start Menu\Programs")}

PROGRAM = r'''
using System; using System.IO; using System.Reflection; using System.Runtime.CompilerServices;
using System.Runtime.InteropServices; using System.Threading; using System.Windows.Forms;
[assembly: AssemblyTitle("Larkspur, a made-up program")]
[assembly: AssemblyFileVersion("@NUMBERS@")]
[assembly: AssemblyInformationalVersion("@VERSION@")]
static class Larkspur
{
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] static extern int RegisterApplicationRestart(string arguments, int flags);
    static Mutex mutex;
    static void Note(string text) { File.AppendAllText(@"C:\larkspur-lab\diary.log", "larkspur @VERSION@ " + text + "\n"); }

    [STAThread] static int Main(string[] arguments)
    {
        try { return Run(arguments.Length == 0 ? "say" : arguments[0]); }
        catch (Exception e) { Console.WriteLine("larkspur @VERSION@ doesn't start: " + e.GetType().Name); return 1; }
    }

    [MethodImpl(MethodImplOptions.NoInlining)] static int Run(string mode)
    {
        string engine = Engine.For@DIGITS@();
        if (mode == "say") { Console.WriteLine("larkspur @VERSION@ with engine " + engine); return 0; }
        mutex = new Mutex(false, "Larkspur is running");
        if (mode == "again") RegisterApplicationRestart("window", 0);
        Note("started (" + mode + ")");
        var window = new Form(); window.Text = "Larkspur @VERSION@";
        window.FormClosing += (sender, e) => {
            e.Cancel = mode == "refuse";
            Note("was told to close: " + e.CloseReason + (e.Cancel ? ", and refused" : ""));
        };
        Application.Run(window);
        return 0;
    }
}
'''
LIBRARY = '''
[assembly: System.Reflection.AssemblyFileVersion("@NUMBERS@")]
public static class Engine
{
    @METHODS@
}
'''
HALF = bytes(65 + n % 16 for n in range(256))                  # turns random bytes into 16 letters
KNOWN = {}                                                     # hash of a file's content: the version that it belongs to
CONTENT = {}                                                   # (version, name): path of the file as it was built


def remember(version: str, path: Path, name: str = "") -> Path:
    KNOWN[hashlib.sha256(path.read_bytes()).hexdigest()] = version
    CONTENT[version, name or path.name] = path
    return path


def compiled(folder: Path, name: str, source: str, *options, numbers=None) -> Path:
    """The C# compiler that comes with every Windows. numbers=None leaves out the version record altogether."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "source.cs").write_text(source)
    if numbers is None:
        (folder / "empty.res").write_bytes(bytes.fromhex("00000000 20000000 ffff0000 ffff0000") + bytes(16))
        options = ("/win32res:empty.res", *options)
    compiler = Path(os.environ["WINDIR"], r"Microsoft.NET\Framework64\v4.0.30319\csc.exe")
    done = subprocess.run([compiler, "/nologo", f"/out:{name}", *options, "source.cs"], cwd=folder, capture_output=True, text=True)
    if done.returncode:
        raise SystemExit(done.stdout)
    return folder / name


def build(version: str, *, numbers="same", data=0, size=12_000_000) -> dict:
    """The files of one version: {name: path}. data is the number of big files. They compress to about half their size."""
    numbers = version + ".0" if numbers == "same" else numbers
    folder = LAB / "built" / f"{version}_{numbers}"
    digits, files = version.replace(".", ""), {}
    if not (folder / "larkspur.exe").exists():
        known = [d for d in ("240", "241", "242") if d <= digits]
        methods = "\n    ".join(f'public static string For{d}() {{ return "{version}"; }}' for d in known)
        written = lambda text: text.replace("@NUMBERS@", numbers or "0.0.0.0").replace("@VERSION@", version).replace("@DIGITS@", digits)
        compiled(folder, "engine.dll", written(LIBRARY).replace("@METHODS@", methods), "/target:library", numbers=numbers)
        compiled(folder, "larkspur.exe", written(PROGRAM), "/r:System.Windows.Forms.dll", "/r:engine.dll", numbers=numbers)
        (folder / "help.txt").write_text(f"help for {version}\n")
        (folder / "settings.ini").write_text(f"theme=light ; default of {version}\n")
        (folder / ("legacy.txt" if version == "2.4.0" else "theme.txt")).write_text(f"theme of {version}\n")
    names = ["larkspur.exe"] + [f"data{n}.bin" for n in range(1, data + 1)] + ["engine.dll", "help.txt", "settings.ini",
                                                                               "legacy.txt" if version == "2.4.0" else "theme.txt"]
    for name in names:
        if name.startswith("data") and not (folder / name).exists():
            (folder / name).write_bytes(random.Random(version + name).randbytes(size).translate(HALF))
        files[name] = remember(version, folder / name)
    return files


def compile_only(name: str, numbers, mark: str) -> Path:
    """A library with these four numbers inside, or with no version record. mark makes its bytes different."""
    folder = LAB / "libraries" / f"{name}_{mark}"
    source = LIBRARY.replace("@NUMBERS@", numbers or "0.0.0.0").replace("@METHODS@", f'public const string Mark = "{mark}";')
    return remember(mark, compiled(folder, name, source, "/target:library", numbers=numbers))


# ---- what a machine has of it --------------------------------------------------------------------------------------------
def which(path: Path) -> str:
    """The version that a file belongs to, or how much of a version's file it is. A temporary file can belong to any of them."""
    try:
        content = path.read_bytes()
    except PermissionError:
        return "open in another program"
    version = KNOWN.get(hashlib.sha256(content).hexdigest())
    if version or not content:
        return version or "empty"
    for (version, name), built in CONTENT.items():
        size = built.stat().st_size
        if name == path.name or temporary(path.name):
            if len(content) < size and built.read_bytes().startswith(content):
                return f"first {100 * len(content) // size} % of {version}"
            if len(content) == size and content.rstrip(b"\0") and built.read_bytes().startswith(content.rstrip(b"\0")):
                return f"{100 * len(content.rstrip(bytes(1))) // size} % of {version}, then zeros"
    return "?"


def temporary(name: str) -> bool:
    return name.endswith(".tmp")


UNINSTALLERS = ("unins", "uninstall")


def files_there(folder: Path = None) -> dict:
    folder = folder or HOME
    return {p.relative_to(folder).as_posix(): ("uninstaller" if p.name.startswith(UNINSTALLERS) else which(p))
            for p in sorted(folder.rglob("*")) if p.is_file()} if folder.exists() else {}


def records() -> list:
    """The list of installed programs: (where, name of the key, version)."""
    found = []
    for where, root, view in (("machine", winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_64KEY),
                              ("machine, 32 bit", winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_32KEY),
                              ("user", winreg.HKEY_CURRENT_USER, 0)):
        try:
            with winreg.OpenKey(root, UNINSTALL, 0, winreg.KEY_READ | view) as keys:
                for n in range(winreg.QueryInfoKey(keys)[0]):
                    name = winreg.EnumKey(keys, n)
                    with winreg.OpenKey(keys, name) as key:
                        try:
                            if winreg.QueryValueEx(key, "DisplayName")[0].startswith("Larkspur"):
                                found.append((where, name, winreg.QueryValueEx(key, "DisplayVersion")[0]))
                        except OSError:
                            pass
        except OSError:
            pass
    return found


def remembered_folder() -> str:
    """A registry value that the installers write, and that belongs to the program."""
    for root, view in ((winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_64KEY), (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_32KEY),
                       (winreg.HKEY_CURRENT_USER, 0)):
        try:
            with winreg.OpenKey(root, r"Software\Larkspur", 0, winreg.KEY_READ | view) as key:
                return winreg.QueryValueEx(key, "InstallDir")[0]
        except OSError:
            pass
    return ""


def says(program: Path = None) -> str:
    program = program or HOME / "larkspur.exe"
    if not program.exists():
        return "no program"
    try:
        done = subprocess.run([program], capture_output=True, text=True, timeout=30)
        return done.stdout.strip() or f"nothing, exit code {done.returncode}"
    except OSError as error:
        return f"Windows won't start it: error {error.winerror}"


def powershell(command: str) -> str:
    return subprocess.run(["powershell", "-NoProfile", "-Command", command], capture_output=True, text=True).stdout.strip()


def version_record(program: Path) -> str:
    """The version record inside a program, as PowerShell shows it."""
    return powershell(f"$v = (Get-Item '{program}').VersionInfo; "
                      "'four numbers {0}, FileVersion \"{1}\", ProductVersion \"{2}\"' -f $v.FileVersionRaw, $v.FileVersion, $v.ProductVersion")


def product_version(program: Path) -> str:
    return powershell(f"(Get-Item '{program}').VersionInfo.ProductVersion").strip()


def shortcuts() -> list:
    return [who for who, menu in MENUS.items() if (menu / "Larkspur.lnk").exists()]


def machine(folder: Path = None, extras=True) -> str:
    """One line that is the same for two machines only if they have the same. Temporary files that were left behind aren't in it."""
    versions = {}
    for name, version in files_there(folder).items():
        if not temporary(name) and version != "uninstaller":
            versions.setdefault(version, []).append(name)
    files = "; ".join(f"{version}: {short(names)}" for version, names in sorted(versions.items())) or "no files"
    record = ", ".join(version for _, _, version in records()) or "none"
    line = f"{files} | record {record} | {says(folder / 'larkspur.exe' if folder else None)}"
    return line + (f" | shortcut {'yes' if shortcuts() else 'no'}, value {'yes' if remembered_folder() else 'no'}" if extras else "")


def left_over(folder: Path = None) -> list:
    return [f"{name} ({what})" for name, what in files_there(folder).items() if temporary(name)]


def short(names: list) -> str:
    data = [n for n in names if n.startswith("data")]
    return " ".join(([f"{len(data)} data"] if data else []) + [n for n in names if n not in data])


def clean():
    """Take everything of Larkspur off the machine, by force."""
    for picture in ("larkspur.exe",):
        subprocess.run(["taskkill", "/f", "/im", picture], capture_output=True)
    for folder in (HOME, *HOME.parent.glob("Larkspur.*"), Path(os.environ["LOCALAPPDATA"], r"Programs\Larkspur"),
                   Path(os.environ["ProgramFiles(x86)"], "Larkspur")):
        shutil.rmtree(folder, ignore_errors=True)
    for where, name, _ in records():
        root = "HKCU" if where == "user" else "HKLM"
        subprocess.run(["reg", "delete", rf"{root}\{UNINSTALL}\{name}", "/f", "/reg:32" if "32" in where else "/reg:64"], capture_output=True)
    for root in ("HKLM", "HKCU"):
        for view in ("/reg:64", "/reg:32"):
            subprocess.run(["reg", "delete", rf"{root}\Software\Larkspur", "/f", view], capture_output=True)
    for menu in MENUS.values():
        (menu / "Larkspur.lnk").unlink(missing_ok=True)
        (menu / "Larkspur.new.lnk").unlink(missing_ok=True)
    DIARY.unlink(missing_ok=True)
