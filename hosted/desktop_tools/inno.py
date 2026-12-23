"""Write a small Inno Setup script for Larkspur and compile it. Everything that a test doesn't mention keeps the tool's default."""
import itertools, os, subprocess
from pathlib import Path
from larkspur import LAB, build

COMPILER = Path(os.environ.get("ISCC") or r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe")
APP_ID = "Larkspur-7C1E"                                       # any text; it stays the same for ever
SILENT = "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART"
serial = itertools.count(1)


def setup(version: str, files: dict = None, *, flags="", flags_of={}, directives={}, icons=True, registry="", more="") -> Path:
    """files is {name: path}. flags go to every file, flags_of to single ones. more is text for the end of the script."""
    files = build(version) if files is None else files
    folder = LAB / "inno" / f"{next(serial):03}"
    folder.mkdir(parents=True, exist_ok=True)
    head = {"AppId": APP_ID, "AppName": "Larkspur", "AppVersion": version, "DefaultDirName": r"{autopf}\Larkspur",
            "ArchitecturesInstallIn64BitMode": "x64compatible", "OutputDir": folder, "OutputBaseFilename": f"larkspur-{version}-setup",
            "Compression": "zip/1", **directives}
    lines = ["[Setup]"] + [f"{name}={value}" for name, value in head.items()] + ["", "[Files]"]
    for name, path in files.items():
        words = f"{flags} {flags_of.get(name, '')}".strip()
        lines.append(f'Source: "{path}"; DestDir: "{{app}}"; DestName: "{name}"' + (f"; Flags: {words}" if words else ""))
    if icons:
        lines += ["", "[Icons]", r'Name: "{autoprograms}\Larkspur"; Filename: "{app}\larkspur.exe"']
    lines += ["", "[Registry]", r'Root: HKA; Subkey: "Software\Larkspur"; ValueType: string; ValueName: "InstallDir"; ValueData: "{app}"; '
              "Flags: uninsdeletevalue uninsdeletekeyifempty", *([registry] if registry else []), "", more]
    script = folder / "larkspur.iss"
    script.write_text("\n".join(lines) + "\n", encoding="utf-8-sig")
    done = subprocess.run([COMPILER, "/Q", script], capture_output=True, text=True, errors="replace")
    if done.returncode:
        raise SystemExit(f"{script.read_text(encoding='utf-8-sig')}\n{done.stdout}\n{done.stderr}")
    return folder / f"larkspur-{version}-setup.exe"


def compiler_version() -> str:
    """The compiler names its engine only while it works."""
    empty = LAB / "version.iss"
    empty.write_text("[Setup]\nAppName=x\nAppVersion=1\nDefaultDirName=x\nOutputDir=x\n")
    said = subprocess.run([COMPILER, empty], capture_output=True, text=True, errors="replace").stdout
    return next((line for line in said.splitlines() if "engine version" in line), said[:200])


def silently(installer: Path, more="", silent=SILENT) -> str:
    """The command line. The log goes next to the installer, and a later run replaces it."""
    return f'"{installer}" {silent} /LOG="{installer.parent / "setup.log"}" {more}'.strip()


def log_of(installer: Path) -> str:
    path = installer.parent / "setup.log"
    return path.read_text(encoding="utf-8-sig", errors="replace") if path.exists() else ""
