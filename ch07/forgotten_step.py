"""The fault that a kill at every step didn't find.

This is the undo log with an earlier version of its two clean-up functions. They delete a file and the folders it
leaves empty, and count that as one step. So no planned kill ever lands between the two. A real one can.
Compare kill_recovery.py, which gives the finished version the same 300 random kills.
"""
import json, os, random, subprocess, sys, tempfile, time
from collections import Counter
from pathlib import Path

import installers
from installers import V240, V241


def remove(path: Path):
    installers.tick()
    path.unlink(missing_ok=True)
    for folder in path.parents:                    # not a step of its own: that is the fault
        try:
            folder.rmdir()
        except OSError:
            break


def clear(folder: Path):
    for file in sorted(folder.glob("*")):
        remove(file)


if sys.argv[1:2] == ["child"]:
    installers.remove, installers.clear = remove, clear
    job, machine = sys.argv[2], Path(sys.argv[3])
    there, back = installers.make_plan(V240, V241), installers.make_plan(V241, V240)
    if job == "recover":
        installers.recover(machine)
    elif job == "once":
        installers.undo_log(machine, there)
        print(installers.steps)
    else:
        print("go", flush=True)
        for _ in range(500):
            installers.undo_log(machine, there)
            installers.undo_log(machine, back)
    sys.exit()

from kill_every_step import contents, expected, fresh

machine = Path(tempfile.mkdtemp()) / "machine"
WHOLE = {"2.4.0": expected(V240), "2.4.1": expected(V241)}


def child(job: str, kill=0) -> list:
    return [sys.executable, __file__, "child", job, str(machine)], {**os.environ, "KILL_AT": str(kill)}


def verdict() -> str:
    """After recovery: a whole version, a whole version plus an empty folder, or a mixture."""
    command, env = child("recover")
    subprocess.run(command, env=env, check=True)
    found = contents(machine, ignore=())
    if found in WHOLE.values():
        return "whole"
    return "empty folder left" if contents(machine) in WHOLE.values() else "mixture"


fresh(machine, V240)
command, env = child("once")
total = int(subprocess.run(command, env=env, check=True, capture_output=True, text=True).stdout)
planned, by_chance = Counter(), Counter()
for kill in range(1, total + 1):
    fresh(machine, V240)
    command, env = child("once", kill)
    assert subprocess.run(command, env=env).returncode == 137
    planned[verdict()] += 1
for _ in range(300):
    fresh(machine, V240)
    command, env = child("loop")
    with subprocess.Popen(command, env=env, stdout=subprocess.PIPE, text=True) as process:
        process.stdout.readline()
        time.sleep(random.uniform(0, 0.3 if os.name == "nt" else 0.03))    # one round takes longer on Windows
        process.kill()
    by_chance[verdict()] += 1
print("killed at every step:    ", dict(planned))
print("killed at random moments:", dict(by_chance))
