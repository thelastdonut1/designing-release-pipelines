"""Sign an old installer with minisign, rename it, verify it again.

    python renamed.py path/to/minisign       # we used 2.0.1, built from source
"""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path

minisign = str(Path(shutil.which(sys.argv[1]) or sys.argv[1]).resolve())
work = Path(tempfile.mkdtemp())
env = {**os.environ, "MINISIGN_CONFIG_DIR": str(work)}


def run(*args):
    done = subprocess.run([minisign, *args], cwd=work, env=env, capture_output=True, text=True)
    return done.returncode, done.stdout.strip()


run("-G", "-W")                                              # a key pair, no password
old, new = "larkspur-2.3.0-setup.exe", "larkspur-2.4.1-setup.exe"
(work / old).write_bytes(b"the 2.3.0 installer, with the bug that 2.4.1 fixes")
run("-S", "-m", old)
signature = next(p.name for p in work.iterdir() if p.name.startswith(old + "."))
shutil.copy(work / old, work / new)
shutil.copy(work / signature, work / signature.replace("2.3.0", "2.4.1"))
print(f"$ minisign -Vm {new}")
code, text = run("-V", "-m", new)
print(text)
print("$ echo $?")
print(code)
