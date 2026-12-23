r"""Put a setup.exe through the installer gate: a Python program, packed with PyInstaller, in an Inno Setup installer.

    python -m PyInstaller --noconfirm --clean --windowed larkspur.py
    python gate.py list dist/larkspur "Program Files/Larkspur/2.4.1" built.json
    ISCC /O. /DVersion=2.4.1 /DBuilt=dist\larkspur larkspur.iss

Then, on a clean machine:

    python gate_larkspur.py 2.4.1                                installs larkspur-2.4.1-setup.exe
    python gate_larkspur.py 2.4.1 larkspur-2.4.0-setup.exe       the same after 2.4.0, as customers will

In your own project, keep gate.py and larkspur.iss beside this file. Here they are one folder up.
"""
import json, sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from gate import gate

version, *earlier = sys.argv[1:]
folder, newest = r"C:\Program Files\Larkspur", f"larkspur-{version}-setup.exe"
silent = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"]
built = json.loads(Path("built.json").read_text())
expected = built | dict.fromkeys([                          # None: whatever is in them
    "Program Files/Larkspur/unins000.dat", "Program Files/Larkspur/unins000.exe",
    "ProgramData/Microsoft/Windows/Start Menu/Programs/Larkspur.lnk",
    f"[installed, HKLM] Larkspur version {version} {version}"])
problems = gate(expected, version,
                install=[[file, *silent] for file in [*earlier, newest]],
                start=[rf"{folder}\{version}\larkspur.exe", "--version"],
                remove=[folder + r"\unins000.exe", *silent])
print("\n".join(problems) or "nothing to report")
sys.exit(bool(problems))
