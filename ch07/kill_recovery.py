"""Two harder tests of the undo log.

1. Kill the installer at every step, then kill the recovery at every step it takes, then let recovery finish.
2. Kill the installer with a real kill, at random moments, a few hundred times.
"""
import os, random, subprocess, sys, tempfile, time
from collections import Counter
from pathlib import Path

from kill_every_step import HERE, STATES, contents, expected, fresh, run

machine = Path(tempfile.mkdtemp()) / "machine"


def end_state(start, end):
    return next((s for s in (start, end) if contents(machine, ignore=()) == expected(STATES[s])), "mixed")


def twice(start, end):
    fresh(machine, STATES[start])
    total, ends = run("undo_log", start, end, machine), Counter()
    for first in range(1, total + 1):
        second = 0
        while True:
            second += 1
            fresh(machine, STATES[start])
            run("undo_log", start, end, machine, first)
            env = {**os.environ, "KILL_AT": str(second)}
            code = subprocess.run([sys.executable, HERE / "installers.py", "recover", start, end, machine],
                                  env=env, capture_output=True).returncode
            if code == 0:                                   # recovery has fewer steps than that: done with this one
                break
            run("recover", start, end, machine)
            ends[end_state(start, end)] += 1
    return ends


def at_random(start, end, times):
    ends = Counter()
    command = [sys.executable, "-c", "import sys, installers as i; from pathlib import Path; r = Path(sys.argv[1]);"
               "print('go', flush=True); [i.undo_log(r, i.make_plan(a, b)) for _ in range(500)"
               " for a, b in ((i.V240, i.V241), (i.V241, i.V240))]", str(machine)]
    for _ in range(times):
        fresh(machine, STATES[start])
        with subprocess.Popen(command, cwd=HERE, stdout=subprocess.PIPE, text=True) as child:
            child.stdout.readline()
            time.sleep(random.uniform(0, 0.3 if os.name == "nt" else 0.03))    # one round takes longer on Windows
            child.kill()                                    # kill -9, or TerminateProcess on Windows
        run("recover", start, end, machine)
        ends[end_state(start, end)] += 1
    return ends


if __name__ == "__main__":
    print("killed again during recovery:", dict(twice("2.4.0", "2.4.1")))
    print("killed at random moments:    ", dict(at_random("2.4.0", "2.4.1", 300)))
