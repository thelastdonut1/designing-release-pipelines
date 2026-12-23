"""An upgrade that doesn't fit on the disk: 2.4.0 is there, and 2.4.1 is bigger than what's free.   python disk_full.py inno|nsis

The disk is a small virtual one, made with diskpart, which comes with Windows and needs an administrator.
"""
import importlib, shutil, subprocess, sys
from pathlib import Path
from larkspur import LAB, build, clean, files_there, left_over, machine, records, says
from processes import run

LAB.mkdir(exist_ok=True)
tool = importlib.import_module(sys.argv[1])
image, disk = LAB / "small.vhd", Path("S:/")
folder = Path("S:/Larkspur")


def diskpart(*lines):
    script = LAB / "diskpart.txt"
    script.write_text("\n".join(lines) + "\n")
    done = subprocess.run(["diskpart", "/s", str(script)], capture_output=True, text=True)
    if done.returncode:
        raise SystemExit(done.stdout)


def free() -> str:
    return f"{shutil.disk_usage(disk).free / 1e6:.0f} MB free"


if not image.exists():
    diskpart(f"create vdisk file={image} maximum=100 type=fixed", f"select vdisk file={image}", "attach vdisk", "create partition primary",
             "format fs=ntfs quick label=small", "assign letter=S")
clean()
where = {"inno": f'/DIR="{folder}"', "nsis": f"/D={folder}"}[tool.__name__]
small, big = tool.setup("2.4.0", build("2.4.0", data=4)), tool.setup("2.4.1", build("2.4.1", data=8))
print("first installation, 48 MB:", run(tool.silently(small, where)), "|", machine(folder), "|", free())
code = run(tool.silently(big, where))
print(f"upgrade, 96 MB: exit code {code} after {run.seconds:.1f} s\n  {machine(folder)}\n  left over: {left_over(folder) or 'nothing'} | {free()}")
for line in [text[26:] for text in tool.log_of(big).splitlines() if any(word in text for word in ("space", "Message box", "Rolling", "Deleting", "exit code"))][:14]:
    print("  log:", line)
clean()
shutil.rmtree(folder, ignore_errors=True)
print("a first installation of 96 MB: exit code", run(tool.silently(big, where)), "|", machine(folder), "|", free())
clean()
shutil.rmtree(folder, ignore_errors=True)
