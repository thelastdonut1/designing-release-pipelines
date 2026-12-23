"""Run a build command so that the clock, Python's random hashes and the PATH can't change what it makes.

    python repeatable.py pyinstaller --clean larkspur.spec

Run it in a Git repository. SOURCE_DATE_EPOCH works for every tool that follows it. The PATH matters on Windows, where
PyInstaller takes libraries from any folder on it, so there it is cut down to Python's folders and Windows' own. If your
build starts another program, such as Git, add its folder. What else can differ, build_twice.py can find.
"""
import os, shutil, subprocess, sys
from pathlib import Path

command = [shutil.which(sys.argv[1]) or sys.argv[1], *sys.argv[2:]]            # found before the PATH gets shorter
when = subprocess.check_output(["git", "log", "-1", "--format=%ct"], text=True).strip()
fixed = {"SOURCE_DATE_EPOCH": when, "PYTHONHASHSEED": "1"}   # the commit's time, any number
if os.name == "nt":
    windows = os.environ["SystemRoot"]
    python = dict.fromkeys([str(Path(sys.executable).parent), sys.base_prefix])      # a virtual environment has two
    fixed["PATH"] = os.pathsep.join([*python, windows + r"\System32", windows])
sys.exit(subprocess.run(command, env=os.environ | fixed).returncode)
