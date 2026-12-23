"""Larkspur, a made-up product to try Windows Installer on: its program, its packages, and what a machine has of it."""
import ctypes, itertools, os, re, shutil, subprocess, time, winreg
from pathlib import Path
import msi

LAB = Path(r"C:\larkspur-lab")                               # everything we make, except what gets installed
HOME = Path(os.environ["ProgramW6432"], "Larkspur")          # where the packages install to
ACTIONS, DIARY = LAB / "actions.log", LAB / "program.log"    # written by custom actions, and by the program itself
FAMILY = "{0D6C1F5E-2C0B-4B0E-9B62-5A1E2D7C4A10}"            # the upgrade code
PROGRAM, SETTINGS = "{4B5C0A3D-7E0F-4C39-8C55-1D0B6E1F2A21}", "{9E2F7B64-53C1-4D7A-A5D8-3F6C8B9D0E32}"    # component codes

SOURCE = r'''
using System;
using System.IO;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using System.Windows.Forms;

[assembly: AssemblyTitle("Larkspur, a made-up program")]
[assembly: AssemblyFileVersion("@NUMBERS@")]
[assembly: AssemblyInformationalVersion("@VERSION@")]

static class Larkspur
{
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)]
    static extern int RegisterApplicationRestart(string arguments, int flags);

    static FileStream held;

    static void Note(string text)
    {
        File.AppendAllText(@"C:\larkspur-lab\program.log", "larkspur @VERSION@ " + text + Environment.NewLine);
    }

    [STAThread]
    static void Main(string[] arguments)
    {
        if (arguments.Length == 0) Console.WriteLine("larkspur @VERSION@");
        else if (arguments[0] == "console") RunWithoutWindow();
        else OpenWindow(arguments[0]);
    }

    static void RunWithoutWindow()
    {
        Console.CancelKeyPress += (sender, e) => Note("was told to stop: " + e.SpecialKey);
        Note("started (console)");
        System.Threading.Thread.Sleep(120000);
    }

    // "hold" refuses too, and keeps its help file open in a way that nobody can rename
    [MethodImpl(MethodImplOptions.NoInlining)]
    static void OpenWindow(string mode)       // "window"; "register" asks to be started again; "refuse" won't be closed;
    {
        if (mode == "register") RegisterApplicationRestart("restarted", 0);
        if (mode == "hold") held = File.Open(AppDomain.CurrentDomain.BaseDirectory + "help.txt", FileMode.Open, FileAccess.Read, FileShare.Read);
        Note("started (" + mode + ")");
        var window = new Form();
        window.Text = "Larkspur @VERSION@";
        window.FormClosing += (sender, e) =>
        {
            e.Cancel = mode == "refuse" || mode == "hold";
            Note("was told to close: " + e.CloseReason + (e.Cancel ? ", and refused" : ""));
        };
        Application.Run(window);
    }
}
'''


def four_numbers(version: str) -> str:
    return ".".join((version.split("-")[0] + ".0.0").split(".")[:4])


def compile_program(version: str, numbers: str = "", language: str = "0") -> Path:
    """The C# compiler that comes with every Windows makes the program. numbers is the version inside the file.
    With a language, such as 1033 for US English, the version record is written by hand and needs rc.exe from the SDK."""
    numbers = numbers or four_numbers(version)
    folder = LAB / "programs" / f"{version}_{numbers}_{language}"
    if not (folder / "larkspur.exe").exists():
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "larkspur.cs").write_text(SOURCE.replace("@VERSION@", version).replace("@NUMBERS@", numbers))
        compiler = Path(os.environ["WINDIR"], r"Microsoft.NET\Framework64\v4.0.30319\csc.exe")
        options = ["/nologo", "/out:larkspur.exe", "/r:System.Windows.Forms.dll", "larkspur.cs"]
        if language != "0":
            commas = numbers.replace(".", ",")
            (folder / "record.rc").write_text(f"""1 VERSIONINFO
FILEVERSION {commas}
PRODUCTVERSION {commas}
BEGIN
  BLOCK "StringFileInfo"
  BEGIN
    BLOCK "{int(language):04X}04B0"
    BEGIN
      VALUE "FileVersion", "{version}"
      VALUE "ProductVersion", "{version}"
    END
  END
  BLOCK "VarFileInfo"
  BEGIN
    VALUE "Translation", {language}, 1200
  END
END
""")
            kits = Path(os.environ["ProgramFiles(x86)"], r"Windows Kits\10\bin")
            subprocess.run([max(kits.glob(r"10.*\x64\rc.exe")), "/nologo", "record.rc"], cwd=folder, check=True)
            options.insert(1, "/win32res:record.res")
        subprocess.run([compiler, *options], cwd=folder, check=True)
    return folder / "larkspur.exe"


serial = itertools.count(1)


def package(version: str, *, name="Larkspur", family=FAMILY, product="", program: Path = None, numbers="", codes=(PROGRAM, SETTINGS),
            language="0", place=2, refuse_newer=True, settings_flags=0, actions=(), per_user=False, folder="Larkspur",
            more_files={}) -> Path:
    """Write a package. place says where the old version is removed: 1 before the transaction, 2 at its start,
    3 at its end, 4 after it. actions are (name, type, command line, sequence number, condition)."""
    made = LAB / "packages" / f"{name.lower().replace(' ', '-')}-{version}-{os.getpid()}-{next(serial)}"
    made.mkdir(parents=True)
    program = program or compile_program(version, numbers, language)
    numbers = numbers or four_numbers(version)
    texts = {"help.txt": f"help for {version}\n", "settings.ini": f"theme=light ; default of {version}\n", **more_files}
    for file, text in texts.items():
        (made / file).write_text(text)
    files = [("larkspur.exe", program, "Program", numbers)] + [
        (file, made / file, "Settings" if file == "settings.ini" else "Program", None) for file in texts]
    keys = {file: "_" + re.sub(r"\W", "_", file) for file, *_ in files}
    order = {"FindRelatedProducts": 25, "LaunchConditions": 100, "CostInitialize": 800, "FileCost": 900, "CostFinalize": 1000,
             "InstallValidate": 1400, "InstallInitialize": 1500, "ProcessComponents": 1600, "UnpublishFeatures": 1800,
             "RemoveRegistryValues": 2600, "RemoveEnvironmentStrings": 3300, "RemoveFiles": 3500, "InstallFiles": 4000,
             "WriteRegistryValues": 5000, "WriteEnvironmentStrings": 5200, "RegisterProduct": 6100, "PublishFeatures": 6300,
             "PublishProduct": 6400, "InstallFinalize": 6600, "RemoveExistingProducts": {1: 1401, 2: 1501, 3: 6550, 4: 6601}[place]}
    if place == 3:
        order["InstallExecute"] = 6500
    number, base = version.split("-")[0], "LocalAppDataFolder" if per_user else "ProgramFiles64Folder"
    rows = {
        "Property": [("ProductCode", product or msi.new_guid()), ("ProductName", name), ("ProductVersion", number),
                     ("ProductLanguage", "1033"), ("Manufacturer", "Nobody"), ("UpgradeCode", family),
                     ("SecureCustomProperties", "NEWERFOUND;OLDERFOUND")] + ([] if per_user else [("ALLUSERS", "1")]),
        "Directory": [("TARGETDIR", None, "SourceDir"), (base, "TARGETDIR", "."),
                      ("INSTALLDIR", base, f"{folder[:8].upper()}|{folder}")],
        "Component": [("Program", codes[0], "INSTALLDIR", 256, None, keys["larkspur.exe"]),
                      ("Settings", codes[1], "INSTALLDIR", 256 + settings_flags, None, keys["settings.ini"])],
        "Feature": [("Everything", None, "Everything", None, 1, 1, "INSTALLDIR", 0)],
        "FeatureComponents": [("Everything", "Program"), ("Everything", "Settings")],
        "File": [(keys[file], component, f"FILE{n}|{file}", path.stat().st_size, numbers_, language if numbers_ else None, 0, n)
                 for n, (file, path, component, numbers_) in enumerate(files, 1)],
        "Media": [(1, len(files), None, "#files.cab", None, None)],
        "Registry": [("InstallDir", -1, r"SOFTWARE\Larkspur", "InstallDir", "[INSTALLDIR]", "Program")],
        "Environment": [("Path", "=-PATH" if per_user else "=-*PATH", "[~];[INSTALLDIR]", "Program")],
        "Upgrade": [(family, None, number, None, 1, None, "OLDERFOUND")]                  # lower than ours: remove it
                   + ([(family, number, None, None, 2, None, "NEWERFOUND")] if refuse_newer else []),    # higher: only look
        "LaunchCondition": [("Installed OR NOT NEWERFOUND", "A newer version is already installed.")],
        "CustomAction": [(action, kind, base, command) for action, kind, command, _, _ in actions],
        "InstallExecuteSequence": [(action, None, n) for action, n in order.items()]
                                  + [(action, condition, n) for action, _, _, n, condition in actions],
    }
    return msi.write_package(made / f"{name.lower().replace(' ', '-')}-{version}.msi", rows,
                             {keys[file]: path for file, path, *_ in files})


# ---- Windows Installer, and what it leaves on the machine ------------------------------------------------------------
latest_log = LAB / "none.log"


def msiexec(*arguments, wait=True):
    """Run the engine without any window and without a restart. Returns its exit code."""
    global latest_log
    latest_log = LAB / "logs" / f"{next(serial):03}.log"
    latest_log.parent.mkdir(parents=True, exist_ok=True)
    command = ["msiexec.exe", *map(str, arguments), "/qn", "/norestart", "/l*v", str(latest_log)]
    return subprocess.run(command).returncode if wait else subprocess.Popen(command)


def quote(pattern: str, limit: int = 6):
    """Print the lines of the last verbose log that match, without their time and process columns."""
    text = latest_log.read_text(encoding="utf-16", errors="replace") if latest_log.exists() else ""
    lines = [re.sub(r"^MSI \((.)\) \([^)]*\)( \[[^\]]*\])?: ", r"(\1) ", line).strip() for line in text.splitlines()]
    seen = list(dict.fromkeys(line for line in lines if re.search(pattern, line)))
    for line in seen[:limit]:
        print("        log:", line[:230])


UNINSTALL = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"


def records() -> dict:
    """The products of ours that Windows lists as installed: {product code: version}."""
    found = {}
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            key = winreg.OpenKey(hive, UNINSTALL)
        except OSError:
            continue
        for n in range(winreg.QueryInfoKey(key)[0]):
            code = winreg.EnumKey(key, n)
            with winreg.OpenKey(key, code) as entry:
                try:
                    if winreg.QueryValueEx(entry, "Publisher")[0] == "Nobody":
                        for_one_user = product_info(code, "AssignmentType") == "0"
                        found[code] = winreg.QueryValueEx(entry, "DisplayVersion")[0] + " for one user" * for_one_user
                except OSError:
                    pass
    return found


def product_info(product: str, what: str) -> str:
    """Ask the engine about an installed product."""
    text, size = ctypes.create_unicode_buffer(300), ctypes.c_uint32(300)
    msi.call("MsiGetProductInfoW", product, what, text, ctypes.byref(size))
    return text.value


PATHS = ((winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
         (winreg.HKEY_CURRENT_USER, "Environment"))


def path_entries() -> list:
    found = []
    for hive, key in PATHS:
        with winreg.OpenKey(hive, key) as entry:
            try:
                found += [p for p in winreg.QueryValueEx(entry, "Path")[0].split(";") if "Larkspur" in p]
            except OSError:
                pass
    return found


def say_version(folder: Path = HOME) -> str:
    """Start the program and return the version it names."""
    if not (folder / "larkspur.exe").exists():
        return "-"
    done = subprocess.run([folder / "larkspur.exe"], capture_output=True, text=True)
    return done.stdout.strip().removeprefix("larkspur ") or f"fails with {done.returncode:#x}"


def state(recorded="-", runs="-", settings="-", help="-", path=0) -> str:
    return f"recorded {recorded} | runs {runs} | settings {settings} | help {help} | PATH {path}"


def whole(version: str) -> str:
    return state(version, version, version, version, 1)


def machine(folder: Path = HOME) -> str:
    """What is on this machine, in one line."""
    def last_word(file):
        text = (folder / file).read_text().strip() if (folder / file).exists() else ""
        return "the customer's" if "customer" in text else text.split(" ")[-1] or "-"
    return state(", ".join(sorted(records().values())) or "-", say_version(folder), last_word("settings.ini"),
                 last_word("help.txt"), len(path_entries()))


def edit_settings(safely=False):
    """Change the settings as a customer would, a while after the installation. safely: write a new file, then rename it."""
    time.sleep(5)
    file, text = HOME / "settings.ini", "theme=dark ; changed by the customer\n"
    if safely:
        file.with_suffix(".new").write_text(text)
        os.replace(file.with_suffix(".new"), file)
    else:
        file.write_text(text)


def clean():
    """Take everything of ours off the machine, so that the next experiment starts from nothing."""
    for code in records():
        msiexec("/x", code, "LETGO=1")
    shutil.rmtree(HOME, ignore_errors=True)
    for file in (ACTIONS, DIARY, *LAB.glob("rule*.txt"), LAB / "asleep", LAB / "sleepy"):
        file.unlink(missing_ok=True)
    if left := path_entries():
        print("        (still on a PATH after uninstalling, removed by hand:", left, ")")
        for hive, key in PATHS:
            with winreg.OpenKey(hive, key, 0, winreg.KEY_ALL_ACCESS) as entry:
                text, kind = winreg.QueryValueEx(entry, "Path")
                winreg.SetValueEx(entry, "Path", 0, kind, ";".join(p for p in text.split(";") if "Larkspur" not in p))
    if machine() != state():
        print("        (could not clean the machine:", machine() + ")")


def product_code(package_file: Path) -> str:
    return msi.read_value(package_file, "SELECT `Value` FROM `Property` WHERE `Property` = 'ProductCode'")


def kept_copy(product: str) -> Path:
    """Where the engine keeps the database of an installed product."""
    return Path(product_info(product, "LocalPackage"))


# ---- reporting ---------------------------------------------------------------------------------------------------------
surprises = []


def check(what: str, expected, happened):
    """Compare with what was written down before the run."""
    same = expected == happened
    print(f"{'as expected' if same else 'SURPRISE   '} {what}")
    if not same:
        surprises.append(what)
        print("        expected:", expected)
    print("        happened:", happened)


def look(what: str, happened):
    """Something for which no source gave an answer to compare with."""
    print(f"no forecast {what}\n        happened: {happened}")
