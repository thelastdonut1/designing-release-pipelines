"""Upgrade 2.4.0 to 2.4.1 by copying files in place. Stop after each change and use the machine."""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

from installers import V240, V241, change, make_plan

machine = Path(tempfile.mkdtemp()) / "machine"
plan = make_plan(V240, V241)


def start_program() -> str:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    done = subprocess.run([sys.executable, machine / "programs/larkspur/larkspur.py"], env=env,
                          capture_output=True, text=True)
    return done.stdout.strip() if done.returncode == 0 else done.stderr.strip().split("\n")[-1]


for path, text in plan:
    print("delete " if text is None else "write  ", path)
print(f"\n{'last change made':26}{'uninstall record':18}starting the program")
for stop in range(len(plan) + 1):
    shutil.rmtree(machine, ignore_errors=True)
    for path, text in V240.items():
        change(machine / path, text)
    for path, text in plan[:stop]:
        change(machine / path, text)
    last = "(none)" if stop == 0 else ("delete " if plan[stop - 1][1] is None else "write ") + Path(plan[stop - 1][0]).name
    record = json.loads((machine / "registry/larkspur.json").read_text())["version"]
    print(f"{last:26}{record:18}{start_program()}")
