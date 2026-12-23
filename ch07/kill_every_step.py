"""Kill each installer at every step it takes, and look at the machine it leaves behind."""
import os, random, shutil, subprocess, sys, tempfile, time
from collections import Counter
from pathlib import Path

from installers import OTHERS, V240, V241

HERE, STATES = Path(__file__).parent, {"none": {}, "2.4.0": V240, "2.4.1": V241}


def run(engine, start, end, machine, kill=0):
    env = {**os.environ, "KILL_AT": str(kill), "PYTHONDONTWRITEBYTECODE": "1"}
    done = subprocess.run([sys.executable, HERE / "installers.py", engine, start, end, machine],
                          env=env, capture_output=True, text=True)
    assert done.returncode == (137 if kill else 0), done.stderr
    return int(done.stdout or 0)


def fresh(machine: Path, files: dict):
    shutil.rmtree(machine, ignore_errors=True)
    for path, text in {**OTHERS, **files}.items():
        (machine / path).parent.mkdir(parents=True, exist_ok=True)
        (machine / path).write_text(text)


def contents(machine: Path, ignore=("undo", "undo.log")) -> dict:
    """Every file with its text and every folder, so that an empty leftover folder counts as a difference."""
    found = {}
    for item in machine.rglob("*"):
        name = item.relative_to(machine).as_posix()
        if name.split("/")[0] not in ignore:
            found[name] = None if item.is_dir() else item.read_text()
    return found


def expected(files: dict) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        fresh(Path(tmp) / "m", files)
        return contents(Path(tmp) / "m")


def survey(engine, start, end):
    """What the machine looks like right after each kill, and again after recover()."""
    machine, whole = Path(tempfile.mkdtemp()) / "machine", {expected(STATES[s]).__repr__(): s for s in (start, end)}
    whole = {s: expected(STATES[s]) for s in (start, end)}
    fresh(machine, STATES[start])
    total, at_once, after = run(engine, start, end, machine), Counter(), Counter()
    assert contents(machine) == whole[end]
    for kill in range(1, total + 1):
        fresh(machine, STATES[start])
        run(engine, start, end, machine, kill)
        at_once[next((s for s in whole if contents(machine) == whole[s]), "mixed")] += 1
        run("recover", start, end, machine)
        after[next((s for s in whole if contents(machine, ignore=()) == whole[s]), "mixed")] += 1
    return total, at_once, after


if __name__ == "__main__":
    print(f"{'installer':14}{'job':20}{'kills':>6}   right after the kill        after recover()")
    for engine in ("copy_over", "undo_log", "undo_log_late"):
        for start, end in (("none", "2.4.1"), ("2.4.0", "2.4.1"), ("2.4.1", "none")):
            total, at_once, after = survey(engine, start, end)
            show = lambda c: ", ".join(f"{s} {c[s]}" for s in (start, end, "mixed") if c[s])
            print(f"{engine:14}{start + ' -> ' + end:20}{total:6}   {show(at_once):28}{show(after)}")
