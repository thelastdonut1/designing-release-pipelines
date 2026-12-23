"""Linux only: replace a program while it runs, by writing into it and by renaming over it."""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path

if sys.platform != "linux":
    sys.exit("This demonstration is about Linux.")

with tempfile.TemporaryDirectory() as folder:
    program, fresh = Path(folder, "larkspur"), Path(folder, "larkspur.new")
    shutil.copy(shutil.which("sleep"), program)
    shutil.copy(shutil.which("echo"), fresh)
    running = subprocess.Popen([program, "60"])
    try:
        open(program, "wb")
        print("write into it   allowed")
    except OSError as error:
        print("write into it  ", error.strerror)
    os.replace(fresh, program)
    print("rename over it  done, old program still running:", running.poll() is None)
    print("next start      ", subprocess.run([program, "this is the new one"], capture_output=True, text=True).stdout, end="")
    running.kill()
