"""kill_installer.py, the version for readers, with four real pairs of installers.   python try_kill_installer.py inno|nsis|Beside|Swap kills"""
import json, subprocess, sys
import careful, inno, nsis
from larkspur import HOME, LAB, build, clean

LAB.mkdir(exist_ok=True)
clean()
name, kills = sys.argv[1], int(sys.argv[2])
tool = {"inno": inno, "nsis": nsis, "Beside": careful.Beside, "Swap": careful.Swap}[name]
old, new = (tool.setup(version, build(version, data=4)) for version in ("2.4.0", "2.4.1"))
program = HOME / "larkspur.exe"
if name == "Beside":                                           # the shortcut decides, so the way to start it goes through the shortcut
    shell = "& (New-Object -ComObject WScript.Shell).CreateShortcut('C:\\ProgramData\\Microsoft\\Windows\\Start Menu\\Programs\\Larkspur.lnk').TargetPath"
settings = {"old": tool.silently(old), "new": tool.silently(new),
            "remove": f'"{HOME / "unins000.exe"}" {inno.SILENT}' if name in ("inno", "Beside") else f'"{HOME / "uninstall.exe"}" /S',
            "start": f'powershell -NoProfile -Command "{shell}"' if name == "Beside" else f'"{program}"',
            "folder": str(HOME), "name": "Larkspur", "ignore": ["unins*", "*.tmp"], "kills": kills}
(LAB / "settings.json").write_text(json.dumps(settings, indent=2))
print(f"## {name}")
sys.exit(subprocess.run([sys.executable, "kill_installer.py", LAB / "settings.json"]).returncode)
