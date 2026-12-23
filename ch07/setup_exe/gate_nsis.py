r"""gate_larkspur.py for an installer made from larkspur.nsi: all versions use one folder, and the entries lie in the 32-bit part of the registry."""
import json, sys
from pathlib import Path
from gate import gate

version, *earlier = sys.argv[1:]
folder = r"C:\Program Files\Larkspur"
expected = json.loads(Path("built.json").read_text()) | dict.fromkeys([          # None: whatever is in them
    "Program Files/Larkspur/uninstall.exe", "ProgramData/Microsoft/Windows/Start Menu/Programs/Larkspur.lnk",
    f"[installed, HKLM] Larkspur {version}", r"[HKLM] SOFTWARE\WOW6432Node\Larkspur"])
problems = gate(expected, version,
                install=[[file, "/S"] for file in [*earlier, f"larkspur-{version}-setup.exe"]],
                start=[rf"{folder}\larkspur.exe", "--version"],
                remove=[rf"{folder}\uninstall.exe", "/S"])
print("\n".join(problems) or "nothing to report")
sys.exit(bool(problems))
