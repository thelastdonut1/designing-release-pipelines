"""PyInstaller goes by the date of your source file. Put an older file in its place, and it packs the program of the build before.

    python -m pip install pyinstaller==6.22.3
    python stale_build.py
"""
import os, subprocess, sys, tempfile, time
from pathlib import Path


def build(*options) -> str:
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--log-level", "ERROR", *options, "larkspur.py"],
                   check=True, capture_output=True)
    program = next(p for p in Path("dist/larkspur").iterdir() if p.stem == "larkspur")
    return subprocess.run([program], capture_output=True, text=True).stdout.strip()


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
    os.chdir(folder)
    source = Path("larkspur.py")
    source.write_text('print("larkspur 2.4.0")\n')
    print("built from 2.4.0:                       ", build())
    source.write_text('print("larkspur 2.4.1")\n')
    hour_ago = time.time() - 3600                            # as after copying the file, or unpacking an archive
    os.utime(source, (hour_ago, hour_ago))
    print("then from 2.4.1, whose date is older:   ", build())
    print("the same again, with --clean:           ", build("--clean"))
    os.chdir(tempfile.gettempdir())                          # Windows can't delete the folder that we stand in
