"""An installer step that the undo log knows nothing about, and what a rollback does with it.

The step adds a rule to a file that belongs to the machine, as a custom action might open a port. The three
installers differ only in what they write down about it, and when.
"""
import json, os, subprocess, sys, tempfile
from collections import Counter
from pathlib import Path

from installers import OTHERS, V241, change, clear, entries, make_plan, remove, tick, write

RULES, RULE = "services/firewall.rules", "allow larkspur-sync\n"


def allow_sync(machine: Path):
    tick()
    text = (machine / RULES).read_text()
    (machine / RULES).write_text(text + RULE)


def forget_sync(machine: Path):
    """Safe to run when the rule was never added, because the kill may have come first."""
    tick()
    (machine / RULES).write_text((machine / RULES).read_text().replace(RULE, ""))


def install(machine: Path, note: str):
    log, saved = machine / "undo.log", machine / "undo"
    if note == "undo noted first":
        write(log, json.dumps(["!forget_sync", None]) + "\n", "a")
    allow_sync(machine)
    if note == "undo noted after":
        write(log, json.dumps(["!forget_sync", None]) + "\n", "a")
    for path, text in make_plan({}, V241):
        write(log, json.dumps([path, None]) + "\n", "a")
        change(machine / path, text)
    remove(log)
    clear(saved)


def recover(machine: Path):
    for path, _ in reversed(entries(machine / "undo.log")):
        forget_sync(machine) if path == "!forget_sync" else remove(machine / path)
    remove(machine / "undo.log")


def survey(note: str) -> str:
    machine, results, kill = Path(tempfile.mkdtemp()) / "machine", Counter(), 0
    while True:
        kill += 1
        subprocess.run([sys.executable, "-c", "import shutil, sys; shutil.rmtree(sys.argv[1], True)", machine])
        for path, text in {**OTHERS, RULES: "allow clock\n"}.items():
            (machine / path).parent.mkdir(parents=True, exist_ok=True)
            (machine / path).write_text(text)
        done = subprocess.run([sys.executable, __file__, "install", str(machine), note],
                              env={**os.environ, "KILL_AT": str(kill)})
        if done.returncode == 0:
            break
        subprocess.run([sys.executable, __file__, "recover", str(machine)], check=True)
        ours = [f for f in machine.rglob("*") if "larkspur" in f.name]
        rule = RULE in (machine / RULES).read_text()
        results["rule left behind" if rule and not ours else "clean" if not ours else "installed"] += 1
    return ", ".join(f"{k} {v}" for k, v in sorted(results.items()))


if __name__ == "__main__":
    if sys.argv[1:2] == ["install"]:
        install(Path(sys.argv[2]), sys.argv[3])
    elif sys.argv[1:2] == ["recover"]:
        recover(Path(sys.argv[2]))
    else:
        for note in ("no undo noted", "undo noted after", "undo noted first"):
            print(f"{note:18} after the rollbacks: {survey(note)}")
