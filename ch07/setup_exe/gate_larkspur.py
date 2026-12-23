"""Put a setup.exe through the installer gate: a Python program, packed with PyInstaller, in an Inno Setup installer.

    python gate_larkspur.py 2.4.1                                installs larkspur-2.4.1-setup.exe on a clean machine
    python gate_larkspur.py 2.4.1 larkspur-2.4.0-setup.exe       the same after 2.4.0, as customers will

It needs built.json, the list that gate.py wrote right after the build. In your own project, keep gate.py beside this file.
"""
import json, sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from gate import gate

version, *earlier = sys.argv[1:]
folder, silent = r"C:\Program Files\Larkspur", ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"]
expected = json.loads(Path("built.json").read_text()) | dict.fromkeys([      # what the installer adds; None: any content
    "Program Files/Larkspur/unins000.dat", "Program Files/Larkspur/unins000.exe",
    "ProgramData/Microsoft/Windows/Start Menu/Programs/Larkspur.lnk",
    f"[installed, HKLM] Larkspur version {version} {version}"])

problems = gate(expected, version,
                install=[[setup, *silent] for setup in [*earlier, f"larkspur-{version}-setup.exe"]],
                start=[folder + r"\larkspur.exe", "--version"],
                remove=[folder + r"\unins000.exe", *silent])
print("\n".join(problems) or "nothing to report")
sys.exit(bool(problems))
